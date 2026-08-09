#!/bin/sh
# ═══════════════════════════════════════════════════════════════════
# QEMU NX30Pro uuplugin — 生产级启动脚本
# ═══════════════════════════════════════════════════════════════════
# 运行 NX30Pro aarch64 uuplugin + guardian（QEMU user-mode）
# nft/iptables 使用宿主机原生二进制（ld-musl --library-path）
#
# 可剥离层级：
#   UU_STRACE=1    strace 调试模式（默认关闭）
#   UU_DEBUG=1     详细日志输出

set -e

UU_STRACE="${UU_STRACE:-0}"
UU_DEBUG="${UU_DEBUG:-0}"

RUNDIR="/tmp/uu"
UU_BIN="/opt/uu/bin/uuplugin"
UU_CONF="/opt/uu/conf/uu.conf"
GUARDIAN_BIN="/opt/uu/bin/xuplugin-guardian"

# ── 宿主机二进制路径（/host 需在 docker-compose.yml 中挂载为 /:/host:ro）──
LD_MUSL="/host/lib/ld-musl-x86_64.so.1"
HOST_LIBS="/host/lib:/host/usr/lib"
HOST_NFT="/host/usr/sbin/nft"
HOST_XT="/host/usr/sbin/xtables-nft-multi"

echo "============================================"
echo "  QEMU NX30Pro uuplugin (ld-musl host nft/iptables)"
echo "  Binary:   $UU_BIN"
echo "  Config:   $UU_CONF"
echo "  Guardian: $GUARDIAN_BIN"
echo "  Sysroot:  /arm-root"
echo "============================================"

# ── 验证 /host 已挂载 ──
if [ ! -f "$LD_MUSL" ]; then
    echo "FATAL: /host not mounted! Add to docker-compose.yml: volumes: - /:/host:ro"
    exit 1
fi
echo "[OK] /host mounted ($($LD_MUSL --version 2>&1 | head -1))"

# ═══════════════════════════════════════════════════════════════════
# 安装 ld-musl wrapper：用宿主机原生 nft/iptables 替代 Debian
# 必须在任何 iptables/nft 使用前安装
# ═══════════════════════════════════════════════════════════════════

echo "[L0] Installing host-native wrappers..."

# 1. nft —— 直接透传宿主机二进制
cat > /usr/sbin/nft << NEOF
#!/bin/sh
exec $LD_MUSL --library-path $HOST_LIBS $HOST_NFT "\$@"
NEOF
chmod +x /usr/sbin/nft

# 2. iptables/ip6tables 共享 wrapper —— --dport 自动补 -p tcp
cat > /usr/sbin/iptables.hostwrap << 'IEOF'
#!/bin/sh
SUBCMD=$(basename "$0")
SUBCMD="${SUBCMD%-legacy}"
case "$SUBCMD" in iptables|ip6tables) ;; *) SUBCMD="iptables" ;; esac

# 自动修复: --dport/--sport 前缺 -p tcp
HAS_P=0; NEED_FIX=0
for a in "$@"; do
    [ "$a" = "-p" ] || [ "$a" = "--protocol" ] && HAS_P=1
    case "$a" in --dport|--sport|--dports|--sports) NEED_FIX=1 ;; esac
done
if [ "$NEED_FIX" = "1" ] && [ "$HAS_P" = "0" ]; then
    FIXED=""; DONE=0
    for a in "$@"; do
        case "$a" in --dport|--sport|--dports|--sports)
            [ "$DONE" = "0" ] && { FIXED="$FIXED -p tcp"; DONE=1; } ;;
        esac
        FIXED="$FIXED $a"
    done
    set -- $FIXED
fi
exec /host/lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib \
    /host/usr/sbin/xtables-nft-multi "$SUBCMD" "$@"
IEOF
chmod +x /usr/sbin/iptables.hostwrap

for name in iptables iptables-legacy ip6tables ip6tables-legacy; do
    rm -f "/usr/sbin/$name" 2>/dev/null
    ln -sf /usr/sbin/iptables.hostwrap "/usr/sbin/$name"
done

# 3. xtables-nft-multi —— OpenWrt 子命令映射后透传宿主机
cat > /usr/sbin/xtables-nft-multi << 'XEOF'
#!/bin/sh
case "$1" in
    iptables-nft)        shift; set -- iptables "$@" ;;
    ip6tables-nft)       shift; set -- ip6tables "$@" ;;
    iptables-translate)  shift; set -- iptables-translate "$@" ;;
    ip6tables-translate) shift; set -- ip6tables-translate "$@" ;;
esac
exec /host/lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib \
    /host/usr/sbin/xtables-nft-multi "$@"
XEOF
chmod +x /usr/sbin/xtables-nft-multi

# 4. xtables-legacy-multi → xtables-nft-multi
cat > /usr/sbin/xtables-legacy-multi << 'LEOF'
#!/bin/sh
exec /usr/sbin/xtables-nft-multi "$@"
LEOF
chmod +x /usr/sbin/xtables-legacy-multi

# ── 验证 wrapper 工作正常 ──
NFT_VER=$(nft --version 2>&1)
IPT_VER=$(iptables --version 2>&1)
echo "[OK] wrappers: nft=$NFT_VER"
echo "[OK] wrappers: iptables=$IPT_VER"

if ! nft list tables >/dev/null 2>&1; then
    echo "FATAL: nft failed (ld-musl approach not viable)"
    exit 1
fi
echo "[OK] nft list tables works"

# ═══════════════════════════════════════════════════════════════════
# L0 — 基线运行环境
# ═══════════════════════════════════════════════════════════════════

# ── 清理残留规则 ──
echo "[L0] Cleaning up stale rules from previous runs..."
while iptables -t nat -D OUTPUT -p tcp --dport 16000 -j DNAT --to-destination 127.0.0.1:16000 2>/dev/null; do :; done
while iptables -t nat -D OUTPUT -p tcp --dport 16000 -m mark ! --mark 0x1 -j DNAT --to-destination 127.0.0.1:16000 2>/dev/null; do :; done
while iptables -t nat -D OUTPUT -p tcp --dport 443 -d 127.0.0.1 -j DNAT --to-destination 127.0.0.1:16000 2>/dev/null; do :; done
while iptables -t nat -D PREROUTING -p tcp --dport 16363 -j REDIRECT --to-port 16365 2>/dev/null; do :; done
while iptables -t nat -D PREROUTING -p tcp --dport 14554 -j REDIRECT --to-port 14555 2>/dev/null; do :; done
sed -i '/rglg.uu.163.com/d; /h3crglg.uu.163.com/d' /etc/hosts 2>/dev/null || true
iptables -D INPUT -p tcp -s 127.0.0.1 -d 127.0.0.1 -j DROP 2>/dev/null || true
ip rule del fwmark 0x162 lookup 354 2>/dev/null || true
while ip rule del fwmark 0x163 lookup 163 2>/dev/null; do :; done
while ip rule del fwmark 0x164 lookup 163 priority 32760 2>/dev/null; do :; done
while ip rule del fwmark 0x164 lookup 163 priority 100 2>/dev/null; do :; done
ip route flush table 179 2>/dev/null || true
ip rule del from 0/0 lookup 179 2>/dev/null || true
rm -f /run/uuplugin.pid /run/xuplugin-guardian.pid 2>/dev/null || true
echo "[L0] Stale rules cleaned"

# ── 网桥 + TUN ──
ip link add br-lan type bridge 2>/dev/null || true
ip link set br-lan up 2>/dev/null || true
echo 1 > /proc/sys/net/bridge/bridge-nf-call-iptables 2>/dev/null || true
echo 1 > /proc/sys/net/bridge/bridge-nf-call-ip6tables 2>/dev/null || true
mkdir -p /dev/net
[ -e /dev/net/tun ] || mknod /dev/net/tun c 10 200

# ── natflushd: FIFO IPC daemon ──
rm -f /dev/natflushdev 2>/dev/null
mkfifo /dev/natflushdev 2>/dev/null || true
chmod 666 /dev/natflushdev 2>/dev/null || true
/tmp/natflushd.sh &
echo "[L0] natflushd started"

# ── MITM monitor (with auto-restart watchdog) ──
if [ -x /tmp/uu_mitm_monitor.py ] && command -v python3 >/dev/null 2>&1; then
    grep -q 'rglg.uu.163.com' /etc/hosts 2>/dev/null || \
        echo '127.0.0.1 rglg.uu.163.com' >> /etc/hosts
    iptables -t nat -C OUTPUT -p tcp --dport 16000 -m mark ! --mark 0x1 -j DNAT --to-destination 127.0.0.1:16000 2>/dev/null || \
        iptables -t nat -A OUTPUT -p tcp --dport 16000 -m mark ! --mark 0x1 -j DNAT --to-destination 127.0.0.1:16000 2>/dev/null
    (
        set +e  # survive errors, don't let set -e kill the watchdog
        while true; do
            restart=0
            # 检查1: 端口是否在监听
            if ! ss -tlnp 2>/dev/null | grep -q '127.0.0.1:16000'; then
                echo "$(date '+%H:%M:%S') [MITM] restarting (port 16000 down)" >> /tmp/mitm_monitor.log
                restart=1
            fi
            # 检查2: heartbeat 文件是否超过 60 秒未更新 (hung 检测)
            # 每次 MITM 处理帧/接受连接都会刷新此文件
            if [ "$restart" = "0" ] && [ -f /tmp/mitm_heartbeat ]; then
                age=$(($(date +%s) - $(stat -c %Y /tmp/mitm_heartbeat 2>/dev/null || echo 0)))
                if [ "$age" -gt 60 ] 2>/dev/null; then
                    echo "$(date '+%H:%M:%S') [MITM] restarting (heartbeat stale ${age}s)" >> /tmp/mitm_monitor.log
                    restart=1
                fi
            fi
            if [ "$restart" = "1" ]; then
                pkill -f uu_mitm_monitor.py 2>/dev/null || true
                sleep 2
                python3 /tmp/uu_mitm_monitor.py >> /tmp/mitm_monitor.log 2>&1 &
            fi
            sleep 10
        done
    ) &
    echo "[L0] MITM monitor started (10s watchdog + hung detection)"
else
    echo "[L0] MITM monitor SKIPPED"
fi

# ── lo-guard: uuplugin 可能清除 lo ACCEPT ──
(
    while true; do
        sleep 60
        if ! iptables -C INPUT -i lo -j ACCEPT 2>/dev/null; then
            iptables -I INPUT 1 -i lo -j ACCEPT 2>/dev/null
            [ "$UU_DEBUG" = "1" ] && echo "[L0] re-added lo ACCEPT"
        fi
    done
) &
echo "[L0] lo-guard daemon started"

# ── iptables 基线 ──
iptables -A INPUT -i lo -j ACCEPT 2>/dev/null || true
iptables -A INPUT -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT 2>/dev/null || true

# ── conntrack wrapper（日志记录，调试用）──
modprobe nf_conntrack_netlink 2>/dev/null || true
if command -v conntrack >/dev/null 2>&1 && [ ! -f /usr/sbin/conntrack.real ]; then
    mv "$(command -v conntrack)" /usr/sbin/conntrack.real
fi
cat > /usr/sbin/conntrack << 'CTEOF'
#!/bin/sh
echo "$(date '+%H:%M:%S') conntrack $*" >> /tmp/conntrack_wrapper.log
/usr/sbin/conntrack.real "$@"
RC=$?
echo "  -> exit=$RC" >> /tmp/conntrack_wrapper.log
exit $RC
CTEOF
chmod +x /usr/sbin/conntrack

echo "[L0] stderr capture init" > /tmp/uuplugin_stderr.log

# ── nftables 加速表 ──
for family in ip ip6; do
    for table in XU_ACC_MAIN_mangle XU_ACC_MAIN_nat XU_ACC_MAIN_filter; do
        nft add table $family $table 2>/dev/null || true
    done
done
echo "[L0] nft acceleration tables created"

# ── 策略路由（tun163 设备由 uuplugin 自行创建，watchdog 补地址）──
ip route flush table 163 2>/dev/null || true
ip route add default dev tun163 table 163 2>/dev/null || true
ip rule add fwmark 0x163 lookup 163 2>/dev/null || true

# Xbox 永久路由覆盖: fwmark 0x164 → table 163
ip route add default dev tun163 table 164 2>/dev/null || true
ip rule add fwmark 0x164 lookup 163 priority 100 2>/dev/null || true
echo "[L0] policy routing ready (tun163 to be created by uuplugin)"

# ── WAN1 dummy 接口 (uuplugin 二进制硬编码检查此接口名称) ──
ip link add name WAN1 type dummy 2>/dev/null || true
ip link set WAN1 up 2>/dev/null || true
ip addr add 192.168.100.1/24 dev WAN1 2>/dev/null || true
echo "[L0] WAN1 dummy interface created (uuplugin requirement)"

# ── 泛化 TUN watchdog：监控 uuplugin 创建的所有 tun 设备，补网络配置 ──
# uuplugin 用 TUNSETIFF ioctl 创建设备（QEMU 可翻译），
# 但后续 NETLINK 配置（ip addr/ip link/ip route）在 QEMU user-mode 下失败。
# 此 watchdog 在设备出现后由宿主机原生 ip 命令补上缺失的三个配置。
# 规律: tun{N} ↔ 172.19.{N}.1/24 ↔ table {N}
(
    while true; do
        for tun in $(ip link show type tun 2>/dev/null | grep -oE 'tun[0-9]+'); do
            tun_id=${tun#tun}
            ip link set $tun up 2>/dev/null || true
            ip addr replace 172.19.$tun_id.1/24 dev $tun 2>/dev/null || true
            ip route replace default dev $tun table $tun_id 2>/dev/null || true
        done
        sleep 5
    done
) &
echo "[L0] generic TUN watchdog started (5s, all tun devices)"

# ═══════════════════════════════════════════════════════════════════
# 设备身份
# ═══════════════════════════════════════════════════════════════════

# ── SN 来源: UU_SN 环境变量 → br-lan MAC → 默认值 ──
if [ -n "$UU_SN" ]; then
    SN="$UU_SN"
else
    SN=$(ip addr show br-lan 2>/dev/null | grep 'link/ether' | awk '{print $2}' | head -1 | sed 's/://g')
    [ -z "$SN" ] && SN=$(ip addr show eth0 2>/dev/null | grep 'link/ether' | awk '{print $2}' | head -1 | sed 's/://g')
    [ -z "$SN" ] && SN="55347901036946359222"
fi

# ── 工作目录 + factoryinfo ──
mkdir -p /usr/uufactory /var/tmp/uu /var/run /usr/sbin/uu
rm -f /usr/sbin/uu/.sn /usr/sbin/uu/.uuplugin_uuid /usr/sbin/uu/*.pid 2>/dev/null || true

cat > /usr/uufactory/factoryinfo << EOF
productname=NX30Pro
ethaddr=00:E0:4C:68:00:01
hardversion=VER.A
bootversion=100
manucode=${SN}
EOF

cp /usr/uufactory/factoryinfo /var/tmp/uu/h3c_info
echo "[OK] factoryinfo + h3c_info created (SN=$SN)"

# NX30Pro 真实工厂数据覆盖（修复"网络组件初始化失败"）
if [ -f /opt/uu/conf/factoryinfo.nx30pro ]; then
    cp /opt/uu/conf/factoryinfo.nx30pro /usr/uufactory/factoryinfo
    cp /opt/uu/conf/factoryinfo.nx30pro /var/tmp/uu/h3c_info
    REAL_SN=$(grep 'manucode' /opt/uu/conf/factoryinfo.nx30pro | cut -d'=' -f2)
    [ -n "$REAL_SN" ] && SN="$REAL_SN" && export UU_SN="$SN"
    echo "[OK] NX30Pro real factoryinfo applied (SN=$SN)"
fi

# ── 附加设备身份文件 ──
echo "NX30Pro" > /var/model
echo "$SN" > /usr/sbin/uu/.sn
echo "br-lan" > /var/run/landevname.txt
touch /tmp/.uu_whoami.txt
echo "[OK] /var/model, landevname.txt created"

# ═══════════════════════════════════════════════════════════════════
# 环境变量（二进制通过 getenv 读取）
# ═══════════════════════════════════════════════════════════════════
export DEVICE_TYPE=router
export UU_VENDOR=h3c
export UU_MODEL=h3c-nx30pro
export UU_PLUGIN_VESION=v14.4.20
export UU_FIRMWARE_VERSION=1.0.0
export UU_LAN_IP=192.168.0.1
export UU_LAN_NAME=br-lan
export UU_WAN_IP=0.0.0.0
export DEVICE_MAC=00:E0:4C:68:00:01
export DEVICE_IP=127.0.0.1
export DEVICE_FWMARK=0
export DEVICE_LINK_TYPE=ethernet
export TUN_IP=10.0.0.1
export TUN_NAME=tun163
export ROUTE_DEFAULT_TABLE=main
export ROUTE_FWMARK_TABLE=163
export N_PR_H=0
export HOME=/root
export TZ=CST-8
export UU_SN="$SN"
export RANDOM_UUID=default
echo "[OK] Environment vars set (UU_MODEL=h3c-nx30pro, UU_VENDOR=h3c, SN=$SN)"

# ═══════════════════════════════════════════════════════════════════
# 启动 NX30Pro aarch64 uuplugin (QEMU user-mode)
# ═══════════════════════════════════════════════════════════════════
echo ""
echo "=== Launching NX30Pro uuplugin (aarch64 → qemu-aarch64) ==="
echo "    Binary:  $UU_BIN"
echo "    Config:  $UU_CONF"
echo "    Sysroot: /arm-root"
echo ""

# QEMU 库路径（arm-root/ 包含 ld-musl + libc + libgcc_s + libstdc++ + guardian）
export QEMU_LD_PREFIX=/arm-root

# Plan A: guardian 由 uuplugin 自行 fork+exec（QEMU binfmt_misc 自动翻译）
# 确保 guardian 在 uuplugin 同目录可找到
mkdir -p /opt/uu/bin
if [ -f "$GUARDIAN_BIN" ]; then
    echo "[OK] guardian binary found: $GUARDIAN_BIN"
else
    echo "[WARN] guardian binary NOT found at $GUARDIAN_BIN"
fi

if [ "$UU_STRACE" = "1" ]; then
    echo "[strace] logging to /tmp/strace_uuplugin.log"
    strace -f -tt -y -s 256 \
        -e trace=network,ioctl,clone,fork,execve,exit,exit_group,write \
        -e signal=none \
        -o /tmp/strace_uuplugin.log \
        qemu-aarch64 "$UU_BIN" "$UU_CONF" 2>>/tmp/uuplugin_stderr.log &
else
    qemu-aarch64 "$UU_BIN" "$UU_CONF" 2>>/tmp/uuplugin_stderr.log &
fi
UUPLUGIN_PID=$!
echo "uuplugin PID=$UUPLUGIN_PID (stderr → /tmp/uuplugin_stderr.log)"

# ═══════════════════════════════════════════════════════════════════
# 进程监控 (Plan A: guardian 正交运行，监控 uuplugin 存活)
# ═══════════════════════════════════════════════════════════════════
echo ""
echo "=== Monitoring uuplugin (PID=$UUPLUGIN_PID) ==="
echo "    Guardian is managed by uuplugin (fork+exec)"
echo "    To debug: docker exec -it nx30pro-qemu sh"
echo ""

# 等待 uuplugin 退出，然后重启
STDERR_CHECK=0
while kill -0 $UUPLUGIN_PID 2>/dev/null; do
    sleep 30
    STDERR_CHECK=$((STDERR_CHECK + 1))
    # 每 5 分钟检查一次 stderr 日志是否有新内容
    if [ $STDERR_CHECK -ge 10 ]; then
        STDERR_CHECK=0
        if [ -s /tmp/uuplugin_stderr.log ]; then
            echo "[stderr] uuplugin has errors! (last 5 lines):"
            tail -5 /tmp/uuplugin_stderr.log >&2
        fi
    fi
    echo "[heartbeat] uuplugin PID=$UUPLUGIN_PID alive"
done

echo ""
echo "============================================"
echo "  uuplugin exited (exit code: $?)"
echo "  Guardian should exit automatically"
echo "  Container will restart via Docker policy"
echo "============================================"

# 退出让 Docker 重启
exit 1

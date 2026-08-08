#!/usr/bin/env python3
"""确定 uuplugin TUN 命名/IP/Table 是否硬编码 — 给确定答案"""
import paramiko, re

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*65}")
    print(f"  {t}")
    print(f"{'='*65}")

# ═══════════════════════════════════════════════════════════
# 1. uuplugin 二进制中 TUN 相关字符串
# ═══════════════════════════════════════════════════════════
sec("1. uuplugin 中 TUN 设备名 (硬编码?)")
tun_strings = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -E '^tun[0-9]+$' | sort -u")
print(f"TUN 设备名: {tun_strings if tun_strings else '(none — 动态生成)'}")

# ═══════════════════════════════════════════════════════════
# 2. IP 地址段 172.19.x.1 是否硬编码
# ═══════════════════════════════════════════════════════════
sec("2. uuplugin 中 IP 地址段")
ip_strings = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -oE '172\\.19\\.[0-9]+\\.[0-9]+' | sort -u")
print(f"172.19.x.x IP: {ip_strings if ip_strings else '(none — 运行时计算)'}")

# ═══════════════════════════════════════════════════════════
# 3. 路由表号是否硬编码
# ═══════════════════════════════════════════════════════════
sec("3. uuplugin 中路由表号")
table_strings = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -oE 'table[ ]+[0-9]+' | sort -u")
print(f"路由表引用: {table_strings if table_strings else '(none)'}")
# 也搜搜 fwmark
fwmark_strings = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -i 'fwmark\|0x16[0-9a-f]' | head -20")
print(f"fwmark 引用: {fwmark_strings if fwmark_strings else '(none)'}")

# ═══════════════════════════════════════════════════════════
# 4. 看 uuplugin 是否用 sprintf 生成 TUN 名 (找格式化字符串)
# ═══════════════════════════════════════════════════════════
sec("4. TUN 名格式化字符串")
fmt_strings = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -E 'tun%[dsu]|tun%d' | head -10")
print(f"TUN 格式化: {fmt_strings if fmt_strings else '(none)'}")

# ═══════════════════════════════════════════════════════════
# 5. 对比: natflushd 中是否也硬编码 TUN 名
# ═══════════════════════════════════════════════════════════
sec("5. natflushd (uuclearnat) 中 TUN 引用")
# natflushd is a Python script
natflushd = d("grep -E 'tun|172\\.19\\.' /tmp/natflushd.sh 2>/dev/null | head -20 || echo '(no match)'")
print(f"natflushd.sh: {natflushd if natflushd else '(no TUN refs)'}")
# Also check the Python version
natflushd_py = d("grep -E 'tun|172\\.19\\.' /tmp/natflushd.py 2>/dev/null | head -20 || echo '(no match)'")
print(f"--- natflushd.py ---")
print(natflushd_py if natflushd_py else "(no file)")

# ═══════════════════════════════════════════════════════════
# 6. 当前运行时: 完整 ip rule + 所有 table + 所有 tun
# ═══════════════════════════════════════════════════════════
sec("6. 当前完整网络拓扑")
print("=== ip rule ===")
print(d("ip rule show | sort"))
print("=== all tun devices ===")
print(d("ip -br link show type tun 2>/dev/null"))
print("=== all routing tables with content ===")
for table in d("ip route show table all 2>/dev/null | grep -oP 'table \\K[0-9]+' | sort -u").split('\n'):
    table = table.strip()
    if table:
        routes = d(f"ip route show table {table} 2>/dev/null | wc -l")
        if routes.strip() != '0':
            print(f"table {table}: {routes} routes")
            print(d(f"ip route show table {table} 2>/dev/null | head -3"))

# ═══════════════════════════════════════════════════════════
# 7. 模拟: 如果第3个设备加速, uuplugin 会创建什么?
#    观察 tun163/tun164 出现的时间顺序
# ═══════════════════════════════════════════════════════════
sec("7. TUN 设备分配模式推断")
# 从 dmesg 时间线分析
stdin, stdout, stderr = ssh.exec_command("dmesg | grep -E 'tun[0-9]+.*(entered|left).*promisc' | head -20", timeout=15)
print(stdout.read().decode(errors='replace').strip())

# ═══════════════════════════════════════════════════════════
# 8. 最关键的: 确认 uuplugin 是否 fork/exec /sbin/ip
# ═══════════════════════════════════════════════════════════
sec("8. uuplugin 外部命令调用")
ext_cmds = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -E '^/(sbin|bin|usr/sbin|usr/bin)/' | sort -u")
print(f"外部命令: {ext_cmds if ext_cmds else '(none — 用系统调用, 不依赖外部命令)'}")

# ═══════════════════════════════════════════════════════════
# 9. 确定性回答: 容器内 /bin/ip 可用吗 (uuplugin 可能调用)
# ═══════════════════════════════════════════════════════════
sec("9. 容器内 ip 命令确认")
print(d("file /bin/ip /sbin/ip /usr/bin/ip /usr/sbin/ip 2>/dev/null || echo 'checking...'"))
print("--- which ip ---")
print(d("command -v ip 2>/dev/null || echo '(not found)'"))
print("--- ip version ---")
print(d("ip -V 2>/dev/null || echo '(ip not found!)'"))

ssh.close()
print("\n\nDone.")

#!/usr/bin/env python3
"""深挖 compile:0 根因 — nft/内核兼容性、uuplugin 编译阶段行为"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def host(cmd, timeout=15):
    """在宿主机上执行"""
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*65}")
    print(f"  {t}")
    print(f"{'='*65}")

# ── 宿主机侧 ──
sec("A1. 宿主机 nft 版本")
print(host("nft --version 2>&1"))

sec("A2. 宿主机内核版本 + nf_tables 模块")
print(host("uname -r"))
print("--- loaded nf_tables modules ---")
print(host("lsmod | grep -E 'nf_tables|nft_' | head -20"))

sec("A3. 宿主机 nft 内核特性支持")
print(host("nft --check -f /dev/null 2>&1; echo 'exit:'$?"))
print("--- 宿主机 nft 可用家族 ---")
print(host("nft list ruleset 2>&1 | head -5"))

sec("A4. 宿主机 /host 挂载验证")
print(d("ls -la /host/usr/sbin/nft /host/sbin/nft 2>/dev/null; file /host/usr/sbin/nft 2>/dev/null; file /host/sbin/nft 2>/dev/null"))

# ── 容器内 nft 调用链 ──
sec("B1. 容器内 nft/iptables 实际路径和版本")
print(d("which nft; nft --version 2>&1; echo '---'; which iptables; iptables --version 2>&1"))

sec("B2. ld-musl nft 包装验证")
print(d("ld-musl-aarch64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft --version 2>&1"))
print(d("ld-musl-aarch64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft list ruleset 2>&1 | head -20"))

sec("B3. 容器内 nft 内核兼容性测试")
# 测试能不能创建 nft 表/链
print(d("nft add table ip __TEST_TABLE__ 2>&1; nft add chain ip __TEST_TABLE__ __TEST_CHAIN__ 2>&1; nft list table ip __TEST_TABLE__ 2>&1; nft delete table ip __TEST_TABLE__ 2>&1"))

# ── XU_ACC 表诊断 ──
sec("C1. XU_ACC 表为何为空 — 尝试手动创建看报错")
# uuplugin 可能尝试的复杂规则
test_rule = """
table ip __NAT_TEST__ {
    chain __PREROUTING__ {
        type nat hook prerouting priority dstnat; policy accept;
    }
}
"""
print("尝试创建 nat 表 (type nat):")
print(d(f"""echo '{test_rule}' | nft -f - 2>&1; nft list table ip __NAT_TEST__ 2>&1; nft delete table ip __NAT_TEST__ 2>&1"""))

sec("C2. nft 高级特性测试 (set/map/conntrack)")
test_advanced = """
table ip __ADV_TEST__ {
    set __IPSET__ {
        type ipv4_addr
        flags interval
    }
    chain __PREROUTING__ {
        type filter hook prerouting priority 0; policy accept;
        ip saddr @__IPSET__ counter accept
    }
}
"""
print("尝试 set + interval:")
print(d(f"""echo '{test_advanced}' | nft -f - 2>&1; nft delete table ip __ADV_TEST__ 2>&1"""))

# ── MITM 中 compile 相关上下文 ──
sec("D1. MITM frames 中 compile/acc 完整时间线")
print(d("grep -i 'compile\|acc_ctl\|acc_switch\|XU_ACC' /tmp/mitm_frames.log 2>/dev/null | head -20"))
print("--- monitor ---")
print(d("grep -i 'compile\|acc_ctl\|acc_switch' /tmp/mitm_monitor.log 2>/dev/null | head -20"))

sec("D2. natflushd 是否有加速规则推送")
print(d("grep -E 'ADD|DEL|FLUSH|rule|compile|acc' /tmp/natflushd.log 2>/dev/null | head -20"))

# ── entry.sh 中 nft 相关配置 ──
sec("E1. entry.sh 中 nft/iptables 初始化")
print(d("grep -n 'nft\|iptables\|XU_ACC' /entry.sh 2>/dev/null | head -30"))

sec("E2. 检查 /tmp 下 uuplugin 生成的临时文件")
print(d("ls -la /tmp/ | grep -E 'uu|nft|iptables|acc|rule|compile' 2>/dev/null"))

# ── uuplugin 编译阶段 strace 关键片段 ──
sec("F1. uuplugin 是否尝试写 XU_ACC 表 (strace 抓取)")
# 不能 attach strace 到运行中的进程，看 syscall 历史
print("(需要重启容器来 strace，先看现有证据)")

# 检查 uuplugin 的 nft 调用是否成功
sec("F2. 检查 uuplugin FD 是否有 nft netlink socket")
print(d("for pid in /proc/[0-9]*; do ls -l $pid/fd 2>/dev/null | grep -E 'netlink|nft|nfnetlink' && echo \"  PID=$(basename $pid)\"; done"))

ssh.close()
print("\n\nDone.")

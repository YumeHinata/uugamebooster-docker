#!/usr/bin/env python3
"""验证 tun164 配置后的效果 + 查 uuplugin 二进制调用链"""
import paramiko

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

# A. 当前 tun164 状态
sec("A. tun164 当前配置")
print(d("ip addr show tun164 2>/dev/null"))
print("--- link ---")
print(d("ip link show tun164 2>/dev/null | head -3"))

# B. 检查 212 (Xbox) conntrack — 看流量是否走后路由了
sec("B. 212 当前连接状态")
print(d("conntrack -L -s 192.168.0.212 2>/dev/null | head -20 || cat /proc/net/nf_conntrack 2>/dev/null | grep 'src=192.168.0.212' | head -20"))

# C. iptables 中 212 规则计数
sec("C. iptables 212 规则命中计数")
print(d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null | grep -E '192.168.0.212|Chain'")))
print("--- nat PREROUTING (看 212 的 DNAT 是否命中) ---")
print(d("iptables -t nat -L PREROUTING -n -v 2>/dev/null | grep -E '192.168.0.212|163.163'"))

# D. 看 table 180 路由数量
sec("D. table 180 路由统计")
print("table 180 routes:", d("ip route show table 180 2>/dev/null | wc -l"))
print("table 179 routes:", d("ip route show table 179 2>/dev/null | wc -l"))

# E. uuplugin 二进制字符串 — 正确路径
sec("E. uuplugin 中搜索配置 TUN 的命令引用")
print("=== /opt/uu/bin/uuplugin strings ===")
print(d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -E 'ip route|ip addr|ip link|ifconfig|TUNSET|/sbin/ip|/usr/sbin/ip|netlink|rtnetlink' | head -20 || echo '(no matches)'"))
print("=== system()/popen() 可能调用的命令 ===")
print(d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -E '^/(sbin|usr/sbin|bin|usr/bin)/' | sort -u | head -20 || echo '(none)'"))

# F. 容器内 ip 到底在哪
sec("F. 定位 ip 命令")
print(d("find / -name 'ip' -type f 2>/dev/null | head -10 || echo '(not found)'"))
print(d("dpkg -L iproute2 2>/dev/null | grep '/ip$' || echo '(dpkg not available)'"))

# G. 检查 QEMU 进程现在能否被 strace
sec("G. QEMU 进程 strace (NETLINK)")
qemu_pid = "115"  # from previous run
print(d(f"timeout 3 strace -f -p {qemu_pid} -e trace=sendmsg,recvmsg,socket,bind 2>&1 | head -40 || echo '(strace failed)'"))

ssh.close()
print("\n\nDone.")

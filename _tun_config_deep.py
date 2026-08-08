#!/usr/bin/env python3
"""深挖 uuplugin 配置 TUN 失败的原因 — strace / NETLINK / 外部命令"""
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

# 1. 检查 uuplugin 可用哪些网络配置工具
sec("1. 容器内网络配置工具")
print("=== /sbin/ip ===")
print(d("ls -la /sbin/ip 2>/dev/null || echo '(not found)'"))
print("=== /usr/sbin/ip ===")
print(d("ls -la /usr/sbin/ip 2>/dev/null || echo '(not found)'"))
print("=== which ip ===")
print(d("which ip 2>/dev/null || echo '(not in PATH)'"))
print("=== /sbin/ifconfig ===")
print(d("ls -la /sbin/ifconfig 2>/dev/null || echo '(not found)'"))
print("=== which ifconfig ===")
print(d("which ifconfig 2>/dev/null || echo '(not in PATH)'"))
print("=== /host/usr/sbin/ip (宿主机 ip) ===")
print(d("ls -la /host/usr/sbin/ip 2>/dev/null || echo '(not found)'"))
print("=== /host/sbin/ip ===")
print(d("ls -la /host/sbin/ip 2>/dev/null || echo '(not found)'"))

# 2. 检查 uuplugin 可能会调用的路径
sec("2. QEMU 模拟环境中可见的 /sbin /usr/sbin")
print(d("ls /sbin/ 2>/dev/null | head -30"))
print("--- /usr/sbin ---")
print(d("ls /usr/sbin/ 2>/dev/null | head -30"))

# 3. tun164 当前状态 + 手动配置试试
sec("3. tun164 手动配置测试 (模拟 uuplugin 该做但可能失败的)")
print("=== current tun164 ===")
print(d("ip addr show tun164 2>/dev/null || echo '(not found)'"))
print("=== try: ip addr add 172.19.164.1/24 dev tun164 ===")
print(d("ip addr add 172.19.164.1/24 dev tun164 2>&1; echo 'rc='$?"))
print("=== try: ip link set tun164 up ===")
print(d("ip link set tun164 up 2>&1; echo 'rc='$?"))
print("=== try: ip route add default dev tun164 table 180 ===")
print(d("ip route add default dev tun164 table 180 2>&1; echo 'rc='$?"))
print("=== verify ===")
print(d("ip addr show tun164 2>/dev/null"))
print("ip route show table 180:", d("ip route show table 180"))

# 4. 最关键: strace QEMU 进程看 TUN/NETLINK 系统调用
sec("4. strace - 看 qemu-aarch64 对 NETLINK/TUN 的操作")
qemu_pid = d("ps aux 2>/dev/null | grep 'qemu-aarch64' | grep -v grep | awk '{print $2}' | head -1")
print(f"qemu-aarch64 PID: {qemu_pid}")
if qemu_pid:
    # attach strace 几秒看 NETLINK 和 ioctl
    print("=== Tracing NETLINK/ioctl syscalls (5s) ===")
    print(d(f"timeout 5 strace -f -p {qemu_pid} -e trace=ioctl,sendto,sendmsg,recvmsg,bind,connect,socket 2>&1 | head -60 || echo '(strace failed)'"))
else:
    # 换个方式找
    alt_pid = d("ps aux 2>/dev/null | grep 'qemu' | grep -v grep | awk '{print $2}' | head -1")
    print(f"alt qemu PID: {alt_pid}")

# 5. 看 uuplugin 的完整 stderr (最近)
sec("5. uuplugin stderr 最近 50 行")
print(d("tail -50 /tmp/uuplugin_stderr.log 2>/dev/null || echo '(empty)'"))

# 6. 检查是否存在 NETLINK 权限问题
sec("6. NETLINK socket 测试")
print("=== can we create NETLINK socket? ===")
print(d("python3 -c \"import socket; s=socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, 0); print('NETLINK OK'); s.close()\" 2>&1 || echo 'NO NETLINK'"))

# 7. 查看 QEMU 是否带了特殊参数
sec("7. QEMU 启动命令完整版")
print(d("ps aux 2>/dev/null | grep 'qemu' | grep -v grep"))

# 8. 检查 uuplugin 二进制字符串 — 搜它调用什么命令配置 TUN
sec("8. uuplugin 中搜索 ip/ifconfig/route 字符串引用")
print(d("strings /bin/uuplugin 2>/dev/null | grep -E '^(/sbin/|/usr/sbin/|/bin/).*(ip|ifconfig|route|addr|link)' | head -20 || echo '(no matches)'"))
print("--- 更广搜索 ip route ---")
print(d("strings /bin/uuplugin 2>/dev/null | grep -iE 'ip route|ifconfig|ip link|ip addr|netlink|TUNSET' | head -20 || echo '(no matches)'"))

# 9. 最终：如果可以手动配好 tun164，验证 212 流量
sec("9. 当前 212 conntrack 快速检查")
print(d("conntrack -L -s 192.168.0.212 2>/dev/null | head -10 || echo '(no conntrack tool)'"))

ssh.close()
print("\n\nDone.")

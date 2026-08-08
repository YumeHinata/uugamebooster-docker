#!/usr/bin/env python3
"""分析 tun164 为什么不存在 — 第二轮: 进程、FD、内核日志"""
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

# 1. 找到所有相关进程及其 TUN FD
sec("1. 所有打开 /dev/net/tun 的进程")
print(d("for pid in $(ls /proc/ 2>/dev/null | grep -E '^[0-9]+$'); do "
        "ls -l /proc/$pid/fd 2>/dev/null | grep -q '/dev/net/tun' && "
        "echo \"PID=$pid CMD=$(cat /proc/$pid/cmdline 2>/dev/null | tr '\\0' ' ' | cut -c1-80)\" && "
        "ls -l /proc/$pid/fd 2>/dev/null | grep '/dev/net/tun'; "
        "done"))

# 2. 当前所有 tun 设备
sec("2. 当前所有 TUN 设备")
print(d("ip -d link show type tun 2>/dev/null || ip link show | grep -E '^[0-9]+: tun'"))
print("--- tun163 detail ---")
print(d("ip -d link show tun163 2>/dev/null"))
print("--- tun164 detail ---")
print(d("ip -d link show tun164 2>/dev/null || echo '(tun164 NOT found)'"))

# 3. 完整 ip rule + ip route show table all tun
sec("3. 策略路由全貌")
print("=== ip rule ===")
print(d("ip rule show"))
print("=== table 163 ===")
print(d("ip route show table 163"))
print("=== table 164 ===")
print(d("ip route show table 164 2>/dev/null || echo '(empty)'"))
print("=== table 179 ===")
print(d("ip route show table 179 2>/dev/null || echo '(empty)'"))
print("=== table 180 ===")
print(d("ip route show table 180 2>/dev/null || echo '(empty)'"))

# 4. 测试创建不同名称的 tun 设备
sec("4. 测试创建 tun999 和 tun164")
print("=== try tun999 ===")
print(d("ip tuntap add tun999 mode tun 2>&1; echo 'rc='$?; ip link show tun999 2>&1; ip tuntap del tun999 mode tun 2>&1"))
print("=== try tun164 (in container) ===")
print(d("ip tuntap add tun164 mode tun 2>&1; echo 'rc='$?; ip link show tun164 2>&1; ip tuntap del tun164 mode tun 2>&1"))

# 5. 内核日志中 TUN 相关
sec("5. dmesg TUN/kernel 消息")
# 在宿主机上执行
stdin, stdout, stderr = ssh.exec_command("dmesg | grep -i -E 'tun|TUNSETIFF' | tail -20", timeout=15)
print(stdout.read().decode(errors='replace').strip())

# 6. uuplugin stderr 全文搜索 TUN
sec("6. uuplugin stderr 中 tun 相关")
print(d("grep -i 'tun' /tmp/uuplugin_stderr.log 2>/dev/null | head -30 || echo '(empty)'"))

# 7. MITM frames 中 tun 相关
sec("7. MITM frames 中 tun 搜索")
print(d("grep -i '\"tun\"\\|\"tap\"\\|tun164\\|tun163' /tmp/mitm_frames.log 2>/dev/null | head -20 || echo '(none)'"))

# 8. 检查 uuplugin 二进制中对 TUN 的处理 - 看库依赖
sec("8. uuplugin 链接的库 (看是否依赖 libtuntap)")
print(d("ls /usr/sbin/uu/ 2>/dev/null || echo '(no /usr/sbin/uu)'"))
print(d("ls /bin/ 2>/dev/null | grep -E 'uu|tun' || echo '(no uu/tun in bin)'"))

# 9. strace 追踪 — 如果 QEMU 进程还在，看看它对 /dev/net/tun 做了什么
sec("9. /proc/net/dev 所有 tun 设备")
print(d("cat /proc/net/dev | grep -E 'tun|Inter|face'"))

# 10. 最重要: 对比容器内和宿主机
sec("10. 宿主机 tun 设备列表 (对照)")
stdin, stdout, stderr = ssh.exec_command("ip link show type tun 2>/dev/null", timeout=15)
print(stdout.read().decode(errors='replace').strip())

# 11. 测试: 删除 fd 70 对应的进程后能否创建 tun164
sec("11. /dev/net/tun 当前打开者详情")
# 找到那两个 fd 的所有者
for pid_info in d("for pid in $(ls /proc/ 2>/dev/null | grep -E '^[0-9]+$'); do "
        "ls -l /proc/$pid/fd 2>/dev/null | grep -q '/dev/net/tun' && "
        "echo \"PID=$pid FD=$(ls -l /proc/$pid/fd 2>/dev/null | grep '/dev/net/tun' | awk '{print $9}')\" && "
        "cat /proc/$pid/status 2>/dev/null | grep -E 'Name|Pid|Threads'; "
        "done 2>/dev/null").split('\n'):
    print(pid_info)

ssh.close()
print("\n\nDone.")

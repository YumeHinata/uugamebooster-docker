#!/usr/bin/env python3
"""分析 tun164 为什么不存在 — QEMU / TUNSETIFF / 手动测试"""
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

# A. QEMU 版本
sec("A. QEMU 版本")
print(d("qemu-aarch64 --version 2>&1 | head -3 || echo '(not found)'"))
print("--- qemu-aarch64 path ---")
print(d("which qemu-aarch64 2>/dev/null || echo '(not in PATH)'"))

# B. /dev/net/tun
sec("B. /dev/net/tun 状态")
print(d("ls -la /dev/net/tun 2>/dev/null || echo '(not found)'"))
print(d("ls -la /dev/net/ 2>/dev/null || echo '(no /dev/net)'"))
print(d("ls -la /dev/tun* 2>/dev/null || echo '(no /dev/tun*)'"))

# C. 手动创建 tun164 测试 — 关键!
sec("C. 手动创建 tun164 测试")
print("=== 尝试 ip tuntap add ===")
print(d("ip tuntap add tun164 mode tun 2>&1; echo 'rc='$?"))
print("=== 结果 ===")
print(d("ip link show tun164 2>/dev/null || echo '(tun164 still not found)'"))
# 如果创建成功就删掉
d("ip tuntap del tun164 mode tun 2>/dev/null; echo 'cleanup done' > /dev/null")

# D. uuplugin 当前打开的 TUN FD
sec("D. uuplugin (qemu-aarch64) 打开的 /dev/net/tun")
print(d("ls -l /proc/115/fd 2>/dev/null | grep -E 'tun|/dev/net' | head -10 || echo '(PID 115 not found)'"))
# 找 qemu-aarch64 的 PID
qemu_pid = d("ps aux | grep 'qemu-aarch64.*uuplugin' | grep -v grep | awk '{print $2}' | head -1")
print(f"--- qemu-aarch64 PID: {qemu_pid} ---")
if qemu_pid:
    print(d(f"ls -l /proc/{qemu_pid}/fd 2>/dev/null | grep 'tun' | head -10"))

# E. MITM frames 中 tun164 相关
sec("E. MITM frames 中 'tun164' 搜索")
print(d("grep -i 'tun164\|tun 164\|172.19.164' /tmp/mitm_frames.log 2>/dev/null | head -10 || echo '(none)'"))
print("--- stderr ---")
print(d("grep -i 'tun164\|tun 164' /tmp/uuplugin_stderr.log 2>/dev/null | head -10 || echo '(none)'"))

# F. 检查 ioctl TUNSETIFF — 系统调用层面
sec("F. TUNSETIFF 相关系统信息")
# TUNSETIFF = 0x400454ca on most Linux
print(d("grep -r 'tun' /proc/115/io 2>/dev/null | head -5 || echo '(no io info)'"))
print("--- 当前进程可能有 TUN FD ---")
print(d("ls -l /proc/*/fd 2>/dev/null | grep '/dev/net/tun' | head -10"))

# G. 对比 — 在宿主机上手动创建 tun164
sec("G. 宿主机手动创建 tun164 (对比)")
stdin, stdout, stderr = ssh.exec_command("ip tuntap add tun164 mode tun 2>&1; echo 'rc='$?; ip link show tun164 2>&1; ip tuntap del tun164 mode tun 2>&1", timeout=15)
print(stdout.read().decode(errors='replace').strip())

# H. 检查 Docker 是否有 --device /dev/net/tun
sec("H. Docker compose 中 TUN 设备配置")
stdin, stdout, stderr = ssh.exec_command("cat /root/uugamebooster-docker/docker-compose.yml 2>/dev/null | grep -A2 -B2 -E 'device|tun|cap_add|privileged' | head -20", timeout=15)
print(stdout.read().decode(errors='replace').strip())

# I. 检查 QEMU 启动参数 (是否限制了 TUN 数量)
sec("I. QEMU 进程启动命令行")
if qemu_pid:
    print(d(f"cat /proc/{qemu_pid}/cmdline 2>/dev/null | tr '\\0' ' '"))

# J. 搜索 MITM 中 compile:0 前后是否有 tun 相关
sec("J. compile:0 时间附近的 MITM 完整消息")
print(d("grep -B5 -A5 'compile:0' /tmp/mitm_frames.log 2>/dev/null | head -40 || echo '(not found)'"))

ssh.close()
print("\n\nDone.")

#!/usr/bin/env python3
"""查: 247来源 + ip rule + watchdog 是否受加速方式影响"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def host(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

# 1. 247 是谁 — ARP MAC 对照
print("=== 247 设备身份 ===")
# OUI lookup
mac_line = d("cat /proc/net/arp | grep 192.168.0.247")
print(f"ARP: {mac_line}")
print()

# 2. ip rule — HOST 上查 (容器内 host net 可能有问题)
print("=== ip rule (宿主机直接查) ===")
print(host("ip rule show | grep -E 'from 192.168|fwmark 0x16'"))

# 3. 容器内 ip rule
print("\n=== ip rule (容器内) ===")
print(d("ip rule show 2>/dev/null | head -30"))

# 4. 检查 mangle 规则完整顺序 — 看 Xbox DNS 为什么 0 pkts
print("\n=== mangle PREROUTING 完整 (无 grep) ===")
print(d("iptables-legacy -t mangle -L PREROUTING -n -v 2>/dev/null | head -40"))

# 5. 看 nat PREROUTING 完整顺序
print("\n=== nat PREROUTING 完整 ===")
print(d("iptables-legacy -t nat -L PREROUTING -n -v 2>/dev/null | head -40"))

# 6. Watchdog 是否受加速方式影响 — 关键检查
print("\n=== TUN watchdog 覆盖的设备 ===")
print(d("ip -br link show type tun 2>/dev/null"))
print(d("for t in $(ip link show type tun 2>/dev/null | grep -oE 'tun[0-9]+'); do echo \"$t: $(ip addr show $t 2>/dev/null | grep 'inet ' || echo NO_IP)\"; done"))

# 7. MITM watchdog 状态
print("\n=== MITM watchdog 状态 ===")
print(d("ss -tlnp 2>/dev/null | grep 16000"))
# 看 MITM 重启记录
print(d("grep 'restarting' /tmp/mitm_monitor.log 2>/dev/null | tail -5 || echo '(no restarts)'"))

# 8. 247/MARK 是否来自 uuplugin 自动检测
print("\n=== uuplugin 对247的策略 (MITM frames) ===")
for line in d("grep '192.168.0.247' /tmp/mitm_frames.log 2>/dev/null | tail -3").split('\n'):
    print(line[:200] if line else '')

# 9. Xbox DNS 策略 — 服务端下发了什么
print("\n=== Xbox (212) ConnectReq 策略 ===")
for line in d("grep -A2 'ConnectReq.*212\|Device.*212' /tmp/mitm_frames.log 2>/dev/null | tail -10").split('\n'):
    print(line[:250] if line else '')

ssh.close()

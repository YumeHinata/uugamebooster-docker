#!/usr/bin/env python3
"""Xbox + PC Steam 双设备加速全面检查"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*55}")
    print(f"  {t}")
    print(f"{'='*55}")

# 1. TUN
sec("1. TUN 设备")
print(d("ip -br link show type tun 2>/dev/null"))
print(d("for t in tun163 tun164 tun165; do echo -n \"$t: \"; ip addr show $t 2>/dev/null | grep 'inet ' || echo 'no IP'; done"))

# 2. ip rule
sec("2. 策略路由")
print(d("ip rule show | grep -E 'from 192.168|fwmark 0x16'"))

# 3. mangle 全部
sec("3. mangle PREROUTING")
print(d("iptables-legacy -t mangle -L PREROUTING -n -v 2>/dev/null"))

# 4. nat PREROUTING 全部
sec("4. nat PREROUTING")
print(d("iptables-legacy -t nat -L PREROUTING -n -v 2>/dev/null"))

# 5. 路由表
sec("5. 路由表条目数")
for t in ['163','164','165','179','180','181']:
    n = d(f"ip route show table {t} 2>/dev/null | wc -l")
    if n and n != '0':
        print(f"  table {t}: {n} routes")

# 6. 加速标记连接
sec("6. conntrack (有 mark 的连接)")
out = d("conntrack -L 2>/dev/null | grep -E 'mark=(3[5-9][0-9]|[4-9][0-9][0-9])' | head -15")
if out:
    for line in out.split('\n'):
        print(f"  {line.strip()}")
else:
    n_total = d("conntrack -L 2>/dev/null | grep -c 'mark=0' || echo 0")
    print(f"  无加速标记。总连接: ~{n_total.strip()}")

# 7. Xbox (212) 专用检查
sec("7. Xbox (212) 专用")
print("--- ip rules ---")
print(d("ip rule show | grep 212"))
print("\n--- 212 的 conntrack ---")
for line in d("conntrack -L -s 192.168.0.212 2>/dev/null | head -8").split('\n'):
    print(f"  {line.strip()[:150]}")

# 8. PC (247) 专用检查
sec("8. PC Steam (247) 专用")
print("--- ip rules ---")
print(d("ip rule show | grep 247"))
print("\n--- 247 mark 命中 ---")
print(d("iptables-legacy -t mangle -L PREROUTING -n -v 2>/dev/null | grep 247"))
print("\n--- 247 nat ---")
print(d("iptables-legacy -t nat -L PREROUTING -n -v 2>/dev/null | grep 247"))

# 9. 代理隧道
sec("9. 代理隧道 (目标去重)")
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -v '192.168' | awk '{print $6}' | sort -u | head -15"))

ssh.close()

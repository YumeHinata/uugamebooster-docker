#!/usr/bin/env python3
"""测试: 给 247 (Steam PC) 注入完整 MARK 规则 + 同时确保泛化 TUN watchdog"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*60}")
    print(f"  {t}")
    print(f"{'='*60}")

# ═══════════════════════════════════════════════
# 1. 对比两设备的 MARK 规则
# ═══════════════════════════════════════════════
sec("1. 当前 mangle PREROUTING — 212 vs 247")
print("=== 全部 mangle PREROUTING ===")
all_mangle = d("iptables -t mangle -L PREROUTING -n -v --line-numbers 2>/dev/null")
# 只显示有计数或搜索相关行
for line in all_mangle.split('\n'):
    if any(x in line for x in ['192.168', 'MARK', 'Chain', 'pkts', 'dpt:53', 'dpts:1025', 'RETURN']):
        print(line)

# ═══════════════════════════════════════════════
# 2. 找出 212 有但 247 没有的规则
# ═══════════════════════════════════════════════
sec("2. 212 (Xbox) 独有的规则 — 需要注入到 247")
# 搜索 212 的 MARK 规则
print("=== 212 MARK 规则 ===")
mark_212 = d("iptables -t mangle -S PREROUTING 2>/dev/null | grep '192.168.0.212' | grep -i mark")
print(mark_212 if mark_212 else "(no MARK rules for 212 — checking all...)")
all_212 = d("iptables -t mangle -S PREROUTING 2>/dev/null | grep '192.168.0.212'")
print(f"\n=== 212 全部规则 ===")
print(all_212 if all_212 else "(none)")

print("\n=== 247 全部规则 ===")
all_247 = d("iptables -t mangle -S PREROUTING 2>/dev/null | grep '192.168.0.247'")
print(all_247 if all_247 else "(none)")

# ═══════════════════════════════════════════════
# 3. 注入测试规则: 给 247 加完整的 UDP 高位 MARK
# ═══════════════════════════════════════════════
sec("3. 注入 MARK 规则到 247")

# 先看 247 当前有没有被 MARK 的 DNAT
print("=== 注入前: 247 DNAT 计数 ===")
pre_dnat = d("iptables -t nat -L PREROUTING -n -v 2>/dev/null | grep '192.168.0.247'")
print(pre_dnat if pre_dnat else "(none)")
pre_mark = d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null | grep '192.168.0.247'")
print(f"mangle count: {pre_mark if pre_mark else '(none)'}")

# 注入: 和 212 一样 — UDP 1025:65535 → MARK 0x163
# 但 212 用的是 0x164，247 应该用 0x163 (见 ip rule)
print("\n=== 执行注入 ===")
# 先删除可能存在的旧规则
d("iptables -t mangle -D PREROUTING -s 192.168.0.247 -p udp --dport 1025:65535 -j MARK --set-mark 0x163 2>/dev/null; echo 'old removed' > /dev/null")
# 插入新规则 (在 DNS 规则之后)
cmd = "iptables -t mangle -I PREROUTING -s 192.168.0.247 -p udp --dport 1025:65535 -j MARK --set-mark 0x163 2>&1; echo rc=$?"
print(d(cmd))

print("\n=== 注入后: 247 mangle 规则 ===")
post_mark = d("iptables -t mangle -S PREROUTING 2>/dev/null | grep '192.168.0.247'")
print(post_mark)

# ═══════════════════════════════════════════════
# 4. 等待 10 秒，检查流量
# ═══════════════════════════════════════════════
print("\n等待 10 秒让 Steam 建立连接...")
time.sleep(12)

sec("4. 注入后效果检查")
print("=== 247 mangle 计数 ===")
post_count = d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null | grep '192.168.0.247'")
print(post_count)

print("=== 247 DNAT 计数 ===")
post_dnat = d("iptables -t nat -L PREROUTING -n -v 2>/dev/null | grep '192.168.0.247'")
print(post_dnat if post_dnat else "(none)")

print("=== 247 conntrack (前 15) ===")
ct = d("conntrack -L -s 192.168.0.247 2>/dev/null | head -15")
print(ct if ct else "(no conntrack tool)")

print("=== 247 ACCEPT/加速标记流量 ===")
accept_ct = d("conntrack -L -s 192.168.0.247 2>/dev/null | grep -c 'mark=355' || echo 0")
print(f"mark=0x163 (355) 连接数: {accept_ct}")

# ═══════════════════════════════════════════════
# 5. 同时确保泛化 TUN watchdog 也在测试中生效
# ═══════════════════════════════════════════════
sec("5. TUN 设备当前状态 (确认泛化 watchdog 需要覆盖的范围)")
print(d("ip -br link show type tun 2>/dev/null"))
print("table 163 routes:", d("ip route show table 163 2>/dev/null | wc -l"))
print("table 164 routes:", d("ip route show table 164 2>/dev/null | wc -l"))

ssh.close()
print("\n\nDone. 请现在尝试用 Steam 打开商店/登录，观察是否连通。")

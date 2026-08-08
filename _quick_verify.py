#!/usr/bin/env python3
"""快速验证: TUN 分配逻辑 + 设备类型限制"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=20):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*60}")
    print(f"  {t}")
    print(f"{'='*60}")

# 1. 快速 strings: 只搜关键模式 (避免超时)
sec("1. uuplugin 中 TUN 分配模式")
# 用 head 限制输出
print("=== tun + 数字 ===")
tun_nums = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -E '^tun[0-9]{2,4}$' | sort -u")
print(tun_nums if tun_nums else "(none — 动态计算)")

print("=== 172.19.x 网段 ===")
ip_subnet = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -oE '172\\.19\\.[0-9]+' | sort -u | head -10")
print(ip_subnet if ip_subnet else "(none)")

print("=== 设备类型关键词 ===")
dev_types = d("strings /opt/uu/bin/uuplugin 2>/dev/null | grep -iE 'xbox|playstation|phone|pc_type|dev_type|console|mobile' | sort -u | head -15")
print(dev_types if dev_types else "(none)")

# 2. dmesg 完整 TUN 创建历史
sec("2. TUN 完整生命周期 (dmesg)")
stdin, stdout, stderr = ssh.exec_command("dmesg | grep -E 'tun[0-9]+.*(entered|left).*promisc'", timeout=15)
print(stdout.read().decode(errors='replace').strip())

# 3. 当前活跃的加速设备 (从 ip rule + MITM STAT)
sec("3. 当前加速设备")
print("=== ip rule (设备专用) ===")
print(d("ip rule show | grep -E 'from 192.168'"))
print("=== iptables mangle (看哪些设备被 MARK) ===")
print(d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null | grep -E '192.168|MARK' | head -15"))

# 4. table 179 vs 180 路由数对比 — 看两者是否功能对等
sec("4. table 179 vs 180 功能对比")
r179 = d("ip route show table 179 2>/dev/null | wc -l").strip()
r180 = d("ip route show table 180 2>/dev/null | wc -l").strip()
print(f"table 179 (PC):    {r179} routes")
print(f"table 180 (Xbox):  {r180} routes")
# 看看 table 179 的首几条 (如果非空)
if r179 != '0':
    print("--- table 179 sample ---")
    print(d("ip route show table 179 2>/dev/null | head -5"))

# 5. 关键测试: IP 分配模式验证
sec("5. TUN IP 分配验证")
print("tun163 IP:", d("ip addr show tun163 2>/dev/null | grep 'inet '"))
print("tun164 IP:", d("ip addr show tun164 2>/dev/null | grep 'inet '"))
# 推断下一个 TUN 的 IP
print("推断 tun165 IP 应为: 172.19.165.1/24")

ssh.close()
print("\nDone.")

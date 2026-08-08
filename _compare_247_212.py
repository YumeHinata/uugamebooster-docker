#!/usr/bin/env python3
"""247 vs 212 对比 - 为什么 212 加速成功，247 失败"""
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

# 1. 两个设备的 iptables 规则对比
sec("1. iptables nat PREROUTING 完整对比 (两个设备)")
out = d("iptables -t nat -L PREROUTING -n -v 2>/dev/null")
# 找每个设备的规则块
lines = out.split('\n')
for i, line in enumerate(lines):
    if '192.168.0.247' in line or '192.168.0.212' in line or 'Chain' in line:
        print(line)

sec("2. iptables mangle PREROUTING 完整对比")
out = d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null")
lines = out.split('\n')
for i, line in enumerate(lines):
    if '192.168.0.247' in line or '192.168.0.212' in line or 'Chain' in line:
        print(line)

# 3. 两个设备的 ip rule 对比
sec("3. ip rule 对比")
out = d("ip rule show 2>/dev/null")
for line in out.split('\n'):
    if '247' in line or '212' in line:
        print(line)

# 4. tun164 状态 (212 用的)
sec("4. tun164 状态")
print(d("ip -d -s link show tun164 2>/dev/null || echo '(tun164 not found)'"))

# 5. MITM 中 Device 消息 - 看设备类型
sec("5. MITM 中 Device (0x06) 消息 - 设备类型")
print(d("grep 'Device (' /tmp/mitm_frames.log 2>/dev/null | head -10"))

# 6. 两个设备各自的代理隧道对比
sec("6. 212 的代理隧道 (DNAT 目标: 111.2.181.143)")
print(d("ss -tnp 2>/dev/null | grep '111.2.181.143' | head -5"))
print("---")
print("247 的代理隧道 (DNAT 目标: 111.2.181.144)")
print(d("ss -tnp 2>/dev/null | grep '111.2.181.144' | head -5"))

# 7. conntrack 中 212 和 247 的 163.163.x 连接
sec("7. conntrack 中虚假 IP 连接对比")
print("=== 247 ===")
print(d("conntrack -L -s 192.168.0.247 2>/dev/null | grep '163.163' | head -10"))
print("=== 212 ===")
print(d("conntrack -L -s 192.168.0.212 2>/dev/null | grep '163.163' | head -10"))

# 8. 两个设备的 table 路由对比
sec("8. table 179 vs 180 默认路由")
print("table 179 (247):", d("ip route show table 179 2>/dev/null | grep 'default' || echo '(no default)'"))
print("table 180 (212):", d("ip route show table 180 2>/dev/null | grep 'default' || echo '(no default)'"))

# 9. 检查 163.163.192.0/24 在两个 table 中
sec("9. 163.163.192.0/24 路由覆盖")
print("table 179:", d("ip route show table 179 2>/dev/null | grep '163.163.192' | head -5"))
print("table 180:", d("ip route show table 180 2>/dev/null | grep '163.163.192' | head -5"))

# 10. MITM 中 ConnectReq 看设备注册
sec("10. MITM 中 ConnectReq (看加速请求)")
print(d("grep -E 'ConnectReq|ConnectReply' /tmp/mitm_frames.log 2>/dev/null | head -10"))

# 11. 247 的 STAT 中有没有 Steam 相关域名
sec("11. 247 STAT 中的域名列表 (最后 10 个)")
raw = d("grep '192.168.0.247.*STAT.*acc_stat' /tmp/mitm_frames.log 2>/dev/null | tail -10")
import base64, json
for line in raw.split('\n'):
    if 'acc_stat' in line:
        try:
            b64 = line.split('acc_stat\\t')[1].split("'")[0]
            decoded = json.loads(base64.b64decode(b64))
            print(f"  {decoded['domain']['hostname']:50s} acced={decoded['domain']['acced']}  type={decoded['domain']['type']}")
        except:
            pass

# 12. 212 的 STAT 域名
sec("12. 212 STAT 中的域名 (最后 5 个)")
raw = d("grep '192.168.0.212.*STAT.*acc_stat' /tmp/mitm_frames.log 2>/dev/null | tail -5")
for line in raw.split('\n'):
    if 'acc_stat' in line:
        try:
            b64 = line.split('acc_stat\\t')[1].split("'")[0]
            decoded = json.loads(base64.b64decode(b64))
            print(f"  {decoded['domain']['hostname']:50s} acced={decoded['domain']['acced']}  type={decoded['domain']['type']}")
        except:
            pass

ssh.close()
print("\n\nDone.")

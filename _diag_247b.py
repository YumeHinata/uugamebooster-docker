#!/usr/bin/env python3
"""247 补充诊断 - iptables 计数器 + STAT 解码 + 隧道确认"""
import paramiko, base64, json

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

# 1. iptables nat PREROUTING 完整 -v 输出
sec("1. iptables nat PREROUTING -n -v (完整)")
out = d("iptables -t nat -L PREROUTING -n -v 2>/dev/null")
print(out[:5000])

# 2. iptables mangle PREROUTING 完整 -v
sec("2. iptables mangle PREROUTING -n -v (完整)")
out = d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null")
print(out[:5000])

# 3. 查找 acced:true 的 STAT
sec("3. STAT 中 acced:true (真正在加速的流量)")
print(d("grep -c 'acced.*true' /tmp/mitm_frames.log 2>/dev/null || echo 0"))
# 解码几个 acced:true 的看看
raw = d("grep 'acced.*true' /tmp/mitm_frames.log 2>/dev/null | tail -3")
if raw:
    for line in raw.split('\n')[:3]:
        # extract base64 part after acc_stat\t
        if 'acc_stat' in line:
            try:
                b64 = line.split('acc_stat\\t')[1].split("'")[0]
                decoded = json.loads(base64.b64decode(b64))
                print(json.dumps(decoded, indent=2, ensure_ascii=False)[:500])
                print("---")
            except:
                pass
else:
    print("(no acced:true found - 没有任何流量被加速!)")

# 4. 247 的代理隧道连接确认 - 不限定 IP
sec("4. 247 相关代理隧道 (目标端口 6xxx/10xxx)")
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -E ':6[0-9]{3}|:10[0-9]{3}' | head -10"))

# 5. table 179 中是否有 149.154.175.53 (Telegram IP 在 conntrack 中出现)
sec("5. table 179 能否覆盖 conntrack 中的目标 IP")
for ip in ["149.154.175.53", "91.108.56.192", "66.220.149.32", "172.217.116.4"]:
    r = d(f"ip route show table 179 {ip} 2>/dev/null")
    print(f"  {ip}: {'YES: ' + r[:80] if r else 'NOT IN TABLE 179'}")

# 6. 检查 163.163.127.x 是否在本地路由/接口
sec("6. 163.163.127.x 本地路由")
print(d("ip route show table local | grep 163.163"))
print("---")
print(d("ip addr show | grep 163.163"))

# 7. POSTROUTING MASQUERADE 规则
sec("7. iptables nat POSTROUTING (SNAT/MASQUERADE)")
print(d("iptables -t nat -L POSTROUTING -n -v 2>/dev/null"))

# 8. FORWARD 链是否有拦截
sec("8. iptables FORWARD (所有 forward 流量)")
print(d("iptables -L FORWARD -n -v 2>/dev/null | head -30"))

# 9. 检查 DNS 拦截 - 247 是否在用被劫持的 DNS
sec("9. conntrack 中 247 的 DNS 查询")
print(d("conntrack -L -s 192.168.0.247 2>/dev/null | grep 'dport=53' | head -10 || cat /proc/net/nf_conntrack 2>/dev/null | grep '192.168.0.247' | grep 'dport=53' | head -10"))

# 10. 搜索 MITM 中 compile/acc_switch 的完整消息
sec("10. acc_switch/compile 完整上下文")
out = d("grep -A2 -B2 'compile:0' /tmp/mitm_frames.log 2>/dev/null | tail -20")
print(out[:2000] if out else "(none)")

ssh.close()
print("\n\nDone.")

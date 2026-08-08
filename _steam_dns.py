#!/usr/bin/env python3
"""Steam DNS 已确认被劫持，深挖为什么代理不响应"""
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

# 1. 247 所有 STAT 中 acced:true
sec("1. 247 STAT acced:true (Steam 加速成功记录)")
raw = d("grep '192.168.0.247.*acced.*true' /tmp/mitm_frames.log 2>/dev/null | wc -l")
print(f"Count: {raw}")
raw = d("grep '192.168.0.247.*acced.*true' /tmp/mitm_frames.log 2>/dev/null | tail -5")
if raw:
    for line in raw.split('\n'):
        if 'acc_stat' in line:
            try:
                b64 = line.split('acc_stat\\t')[1].split("'")[0]
                decoded = json.loads(base64.b64decode(b64))
                print(f"  {decoded['domain']['hostname']}")
                print(f"    redir={decoded['domain']['redir_ip']}:{decoded['domain']['redir_port']}")
                print(f"    send={decoded['domain']['send']} recv={decoded['domain']['recv']} dur={decoded['domain']['duration']}s")
            except:
                pass
else:
    print("(none - 247 零加速成功记录)")

# 2. 212 所有 STAT acced:true
sec("2. 212 STAT acced:true (Xbox 加速成功记录)")
raw = d("grep '192.168.0.212.*acced.*true' /tmp/mitm_frames.log 2>/dev/null | tail -10")
if raw:
    for line in raw.split('\n'):
        if 'acc_stat' in line:
            try:
                b64 = line.split('acc_stat\\t')[1].split("'")[0]
                decoded = json.loads(base64.b64decode(b64))
                print(f"  {decoded['domain']['hostname']}")
                print(f"    game_id={decoded['game_id']}")
                print(f"    redir={decoded['domain']['redir_ip']}:{decoded['domain']['redir_port']}")
                print(f"    send={decoded['domain']['send']} recv={decoded['domain']['recv']} dur={decoded['domain']['duration']}s")
            except:
                pass
else:
    print("(none)")

# 3. 实时看 247 的 163.163.192.6 连接
sec("3. 247 → 163.163.192.6 实时 conntrack")
print(d("conntrack -L -s 192.168.0.247 2>/dev/null | grep '163.163.192.6' | head -10 || cat /proc/net/nf_conntrack 2>/dev/null | grep '163.163.192.6' | head -10"))

# 4. 212 的 login 相关域名 STAT
sec("4. 212 所有 STAT (含 not_match) — 看登录域名")
raw = d("grep '192.168.0.212.*STAT.*acc_stat' /tmp/mitm_frames.log 2>/dev/null | tail -20")
domains_seen = set()
for line in raw.split('\n'):
    if 'acc_stat' in line:
        try:
            b64 = line.split('acc_stat\\t')[1].split("'")[0]
            decoded = json.loads(base64.b64decode(b64))
            hostname = decoded['domain']['hostname']
            if hostname not in domains_seen:
                domains_seen.add(hostname)
                acced = decoded['domain']['acced']
                rtype = decoded['domain']['type']
                print(f"  {hostname:55s} acced={str(acced):5s} type={rtype}")
        except:
            pass

# 5. MITM frames 中 Steam 相关搜索
sec("5. MITM frames 中 'steam' 搜索")
print(d("grep -i 'steam' /tmp/mitm_frames.log 2>/dev/null | head -10 || echo '(none)'"))

# 6. 检查 compile:0 上下文 — 有没有更多 acc_ctl 消息
sec("6. 所有 acc_ctl / acc_switch 消息")
print(d("grep -i 'acc_ctl\|acc_switch' /tmp/mitm_frames.log 2>/dev/null | head -20 || echo '(none)'"))

# 7. tun163 和 tun164 当前状态
sec("7. TUN 设备状态")
print("=== tun163 ===")
print(d("ip link show tun163 2>/dev/null"))
print("=== tun164 ===")
print(d("ip link show tun164 2>/dev/null || echo '(not found)'"))

# 8. XU_ACC 表是否被 uuplugin 动过
sec("8. XU_ACC 表当前状态")
print("XU_ACC_MAIN_nat:")
print(d("nft list table ip XU_ACC_MAIN_nat 2>/dev/null"))
print("XU_ACC_MAIN_mangle:")
print(d("nft list table ip XU_ACC_MAIN_mangle 2>/dev/null"))
print("--- 搜索其他 nft 表 ---")
print(d("nft list tables 2>/dev/null"))

# 9. 检查 entry.sh 入口 — watchdog 是否在监控 tun164
sec("9. entry.sh 中的 watchdog 逻辑")
print(d("grep -n 'watchdog\|tun16\|while\|sleep\|ip link\|ip addr' /entry.sh 2>/dev/null | head -20 || echo '(no entry.sh)'"))

ssh.close()
print("\n\nDone.")

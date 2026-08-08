#!/usr/bin/env python
"""诊断 MITM 连接生命周期 + 加速隧道双向流量。"""
import paramiko, time

host = '192.168.0.1'
user = 'root'
pwd = 'HADESsamlechen12'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=user, password=pwd, timeout=30)

def run(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

# ════════════════════════════════════════════════════════════
# 1. MITM 连接生命周期 — 断开/重连事件
# ════════════════════════════════════════════════════════════
print("=" * 55)
print(" 1. MITM 连接生命周期 (open/close 事件)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'grep -E \"Connection #|closed|close|error|ERROR|FATAL|reset|timeout\" /tmp/mitm_monitor.log 2>&1 | tail -40'")
print(out if out else "(无连接事件记录)")

# ════════════════════════════════════════════════════════════
# 2. MITM 帧日志 — Register/ConnectReq/Device/Disconnect
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 2. MITM 帧日志 (Register/Connect/Device/Disconnect)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'grep -E \"Register|Connect|Device|Disconnect|DirectAddr|RelayNodes|AccelStatus|Heartbeat\" /tmp/mitm_frames.log 2>&1 | tail -40'")
print(out if out else "(无帧日志)")

# ════════════════════════════════════════════════════════════
# 3. 同时间点 — uuplugin stderr 错误
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 3. uuplugin stderr (ALL errors)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'cat /tmp/uuplugin_stderr.log 2>&1'")
print(out if out.strip() != '[L0] uuplugin stderr log initialized' else "(无错误)")

# ════════════════════════════════════════════════════════════
# 4. TUN163 — 双向流量统计
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 4. TUN163 接口流量 + 状态")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'ip -s link show tun163 2>&1'")
print(out)

# ════════════════════════════════════════════════════════════
# 5. nft 规则计数器 — 加速规则是否命中
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 5. nft 规则命中计数器 (XU_ACC + filter INPUT)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list ruleset 2>&1 | grep -E \"counter packets [1-9]|counter packets [0-9]{2,}\"'")
print(out if out else "(无命中)")

# ════════════════════════════════════════════════════════════
# 6. 全量 nft ruleset (XU_ACC 相关链)
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 6. nft ruleset — XU_ACC_DEVICE 表 (每设备加速规则)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1 | grep DEVICE'")
if out:
    print(out)
    for table in out.split('\n'):
        t = table.strip().split()[-1]  # e.g. "ip XU_ACC_DEVICE_fc8c11bfcf6f"
        if 'DEVICE' in t:
            family = table.strip().split()[0]
            full = f"{family} {t}"
            print(f"\n--- {full} ---")
            o, _ = run(f"docker exec nx30pro-qemu sh -c 'nft list table {family} {t} 2>&1 | head -50'")
            print(o[:1500] if o else "(空)")
else:
    # 尝试模糊匹配
    out, _ = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1'")
    print(f"可用表: {out}")
    dev_tables = [l.split()[-1] for l in out.split('\n') if 'DEVICE' in l]
    for t in dev_tables:
        family = 'ip'
        print(f"\n--- {family} {t} ---")
        o, _ = run(f"docker exec nx30pro-qemu sh -c 'nft list table {family} {t} 2>&1 | head -50'")
        print(o[:1500] if o else "(空)")

# ════════════════════════════════════════════════════════════
# 7. conntrack — 中继连接状态
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 7. conntrack 中继连接 (port 6987, 6000-7000, 163.*)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'conntrack -L 2>&1 | grep -E \"6987|163\\.163|dport=6[0-9]{3}|sport=6[0-9]{3}\" | head -20'")
print(out if out else "(无匹配的中继连接)")

# ════════════════════════════════════════════════════════════
# 8. 策略路由 — 完整状态
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 8. 策略路由 + 路由表 163")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'echo \"=== ip rule 163/179 ===\"; ip rule show | grep -E \"163|179\"; echo \"\"; echo \"=== table 163 ===\"; ip route show table 163'")
print(out)

# ════════════════════════════════════════════════════════════
# 9. natflushd — 客户端通知
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print(" 9. natflushd 客户端通知/ACK")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'grep -E \"CLIENT_NOTIFY|ACK|RX|TX\" /tmp/natflushd.log 2>&1 | tail -30'")
print(out if out else "(无 FIFO 事件)")

# ════════════════════════════════════════════════════════════
# 10. iptables 完整 INPUT/FORWARD (检查 lo DROP 自锁)
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print("10. iptables INPUT + FORWARD (nft 后端)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'echo \"=== INPUT ===\"; iptables -w -t filter -L INPUT -n -v 2>&1 | head -25; echo \"\"; echo \"=== FORWARD ===\"; iptables -w -t filter -L FORWARD -n -v 2>&1 | head -10'")
print(out)

# ════════════════════════════════════════════════════════════
# 11. MITM 时间线 — 所有关键消息时间戳
# ════════════════════════════════════════════════════════════
print("\n" + "=" * 55)
print("11. MITM 帧日志时间线 (最后 60 条)")
print("=" * 55)
out, _ = run("docker exec nx30pro-qemu sh -c 'tail -60 /tmp/mitm_frames.log 2>&1'")
print(out if out else "(空)")

ssh.close()
print("\n" + "=" * 55)
print(" 诊断完成")
print("=" * 55)

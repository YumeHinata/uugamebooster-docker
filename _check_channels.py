#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全面检查加速通道：流量、连接、MITM、nft/iptables"""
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

# ── 1. 进程存活 ──
sec("1. 进程状态")
print(d("ps aux | grep -E 'uuplugin|guardian|qemu|mitm|natflushd' | grep -v grep"))

# ── 2. TUN163 流量 ──
sec("2. TUN163 流量统计 (/proc/net/dev)")
print(d("cat /proc/net/dev | grep -E 'tun163|tun164|utun|Inter|face'"))

# ── 3. TUN163 ip -s 详细 ──
sec("3. TUN163 ip -s link show")
print(d("ip -s link show tun163"))

# ── 4. TUN163 地址 + 详情 ──
sec("4. TUN163 addr + -d link")
print(d("ip addr show tun163; echo '==='; ip -d link show tun163"))

# ── 5. 谁 attach 了 tun163 (FD) ──
sec("5. 谁打开了 tun163 (FD)")
print(d("for pid in /proc/[0-9]*; do ls -l $pid/fd 2>/dev/null | grep -E 'tun163|tun' && echo \"  PID=$(basename $pid)\" ; done"))

# ── 6. table 179 加速路由 ──
sec("6. table 179 路由状态")
print("总数:", d("ip route show table 179 2>/dev/null | wc -l"))
print("linkdown:", d("ip route show table 179 2>/dev/null | grep -c linkdown || echo 0"))
print("--- head 10 ---")
print(d("ip route show table 179 2>/dev/null | head -10"))

# ── 7. utun 存活? ──
sec("7. utun 状态")
print(d("ip link show utun 2>/dev/null || echo '(utun not found)'; ip -d link show utun 2>/dev/null"))

# ── 8. MITM 最近连接事件 ──
sec("8. MITM monitor 最近 30 行")
print(d("tail -30 /tmp/mitm_monitor.log"))

# ── 9. MITM frames log 最近活动 ──
sec("9. MITM frames 最近 20 行")
print(d("tail -20 /tmp/mitm_frames.log"))

# ── 10. MITM 中 t2p_handle FATAL / main link closed ──
sec("10. t2p_handle FATAL / link closed 统计")
print(d("grep -c 'main link closed' /tmp/mitm_frames.log 2>/dev/null || echo 0"))
print(d("grep -c 'FATAL' /tmp/mitm_frames.log 2>/dev/null || echo 0"))
print(d("grep 'main link closed' /tmp/mitm_frames.log 2>/dev/null | tail -5"))

# ── 11. uuplugin → H3C 连接 ──
sec("11. uuplugin TCP 连接 (ss -tnp)")
print(d("ss -tnp 2>/dev/null | grep qemu"))

# ── 12. uuplugin → 加速代理连接 (目标端口 10xxx) ──
sec("12. 加速代理通道 (port 10xxx)")
print(d("ss -tnp 2>/dev/null | grep -E '101[0-9]{2}|102[0-9]{2}' | head -20"))
print("--- 统计 ---")
print("代理连接数:", d("ss -tnp 2>/dev/null | grep -cE '101[0-9]{2}|102[0-9]{2}' || echo 0"))

# ── 13. nft XU_ACC 表 ──
sec("13. XU_ACC nft 表")
print(d("nft list table ip XU_ACC_MAIN_nat 2>/dev/null | head -30 || echo '(empty or not found)'"))
print("--- chain 数量 ---")
print(d("nft list table ip XU_ACC_MAIN_nat 2>/dev/null | grep -c 'chain' || echo 0"))

# ── 14. iptables NAT 规则 (关键!) ──
sec("14. iptables nat POSTROUTING (MASQUERADE + XU_ACC)")
print(d("iptables -t nat -L POSTROUTING -n 2>/dev/null | head -30"))

# ── 15. iptables nat PREROUTING ──
sec("15. iptables nat PREROUTING")
print(d("iptables -t nat -L PREROUTING -n 2>/dev/null | head -20"))

# ── 16. iptables mangle (fwmark) ──
sec("16. iptables mangle OUTPUT (关键打标规则)")
print(d("iptables -t mangle -L OUTPUT -n 2>/dev/null | head -20"))
print("--- PREROUTING ---")
print(d("iptables -t mangle -L PREROUTING -n 2>/dev/null | head -20"))

# ── 17. ip rule 策略路由 ──
sec("17. ip rule show")
print(d("ip rule show"))

# ── 18. natflushd 日志 ──
sec("18. natflushd 最近日志")
print(d("tail -20 /tmp/natflushd.log"))

# ── 19. stderr ──
sec("19. uuplugin stderr")
print(d("wc -c /tmp/uuplugin_stderr.log; cat /tmp/uuplugin_stderr.log"))

# ── 20. 设备检测 (Device 0x06) ──
sec("20. MITM 中 Device 检测")
print(d("grep 'Device ' /tmp/mitm_monitor.log 2>/dev/null | tail -10"))

# ── 21. compile / acc_switch ──
sec("21. compile/acc_switch 搜索")
print(d("grep -i 'compile\|acc_switch\|acc switch' /tmp/mitm_frames.log 2>/dev/null | tail -10"))
print(d("grep -i 'compile\|acc_switch' /tmp/mitm_monitor.log 2>/dev/null | tail -10"))

ssh.close()
print("\n\n=== 通道检查完成 ===")

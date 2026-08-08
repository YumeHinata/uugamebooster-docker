#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""聚焦 192.168.0.247 - Steam 加速为什么不通"""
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

# 1. iptables DNAT 规则 带计数器 (关键!)
sec("1. iptables nat PREROUTING (带计数器 -v)")
print(d("iptables -t nat -L PREROUTING -n -v 2>/dev/null | grep -A1 -E '192.168.0.247|Chain'"))

# 2. iptables mangle PREROUTING 带计数器
sec("2. iptables mangle PREROUTING (带计数器 -v)")
print(d("iptables -t mangle -L PREROUTING -n -v 2>/dev/null | grep -A1 -E '192.168.0.247|Chain'"))

# 3. table 179 中 247 相关路由
sec("3. table 179 中 192.168.0.247 路由")
print(d("ip route show table 179 2>/dev/null | head -5"))
print("---")
print("table 179 total:", d("ip route show table 179 2>/dev/null | wc -l"))

# 4. table 180 (可能是 247 的 table?)
sec("4. table 180")
print(d("ip route show table 180 2>/dev/null"))

# 5. table 164 (247 的 fwmark table?)
sec("5. table 164")
print(d("ip route show table 164 2>/dev/null"))

# 6. tun163 流量 (再次确认)
sec("6. tun163 实时流量")
print(d("ip -s link show tun163"))

# 7. 247 相关的代理隧道
sec("7. device 192.168.0.247 的代理隧道")
# 对照 DNAT 规则中的目标 IP: 111.2.181.144
out = d("ss -tnp 2>/dev/null | grep -E '111.2.181.144|111.2.181.143'")
print(out[:3000] if out else "(none)")

# 8. MITM 中 247 相关 FATAL/错误
sec("8. MITM frames 中 247 相关错误")
print("--- main link closed ---")
print(d("grep '192.168.0.247.*main link closed' /tmp/mitm_frames.log 2>/dev/null | tail -5"))
print("--- 247 STAT 最近 3 条 ---")
print(d("grep '192.168.0.247.*STAT.*acc_stat' /tmp/mitm_frames.log 2>/dev/null | tail -3"))

# 9. 看一条完整的 STAT 内容
sec("9. 完整 STAT 消息内容 (看加速统计)")
print(d("grep '192.168.0.247.*STAT.*acc_stat' /tmp/mitm_frames.log 2>/dev/null | tail -1"))

# 10. Connection 生命周期 - 247 首次出现
sec("10. MITM monitor 中 247 相关事件")
print(d("grep -E '192.168.0.247|Device.*0x06' /tmp/mitm_monitor.log 2>/dev/null | tail -10"))

# 11. nft XU_ACC 全量
sec("11. XU_ACC nft 表全量")
print(d("nft list table ip XU_ACC_MAIN_nat 2>/dev/null"))
print("---")
print(d("nft list table ip XU_ACC_MAIN_mangle 2>/dev/null"))

# 12. 检查 247 DNAT 目标 163.163.127.254, 163.163.127.99 是什么
sec("12. 虚假 IP 解析 (163.163.127.x)")
print(d("ip route get 163.163.127.254 2>/dev/null"))
print("---")
print(d("ip route get 163.163.127.99 2>/dev/null"))

# 13. 检查 hosts 文件
sec("13. /etc/hosts")
print(d("cat /etc/hosts 2>/dev/null"))

# 14. 看 247 是否在连接跟踪中有流量
sec("14. conntrack 中 247 流量")
print(d("conntrack -L -s 192.168.0.247 2>/dev/null | head -20 || cat /proc/net/nf_conntrack 2>/dev/null | grep '192.168.0.247' | head -20"))

# 15. 检查 nft/iptables 的 filter 表是否有 DROP 247
sec("15. filter 表是否有拦截规则")
print(d("iptables -L FORWARD -n -v 2>/dev/null | grep -E '192.168.0.247|DROP.*247' || echo '(no match)'"))

# 16. 看下 utun 还在不在 (之前的旧 TUN)
sec("16. utun 残留检查")
print(d("ip link show utun 2>/dev/null || echo '(utun not found - good)'"))

ssh.close()
print("\n\nDone.")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最终精确诊断 - 关键数据点"""
import paramiko, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode('utf-8', errors='replace').strip()

def sec(title):
    print(f"\n{'=' * 70}")
    print(title)
    print('=' * 70)

# 1. MITM frames log 最后 50 行 (最新活动)
sec("1. MITM frames log 最后 80 行 (最新协议活动)")
out = docker("tail -n 80 /tmp/mitm_frames.log 2>/dev/null")
print(out[:12000])

# 2. MITM 中搜索 "closed" 和 "Connection"
sec("2. MITM 连接生命周期 (closed/Connection #)")
out = docker("grep -E 'closed|Connection #|READY|FATAL' /tmp/mitm_monitor.log 2>/dev/null")
print(out[:5000] or "(nothing found)")

# 3. MITM 帧日志中搜索 "Closed" 追迹
sec("3. MITM frames 中搜索 'closed'")
out = docker("grep -i 'closed' /tmp/mitm_frames.log 2>/dev/null | tail -20")
print(out[:3000] or "(nothing in frames)")

# 4. 查找 compile 完整消息
sec("4. 搜索 compile 完整日志 (frames log)")
out = docker("grep -i 'compile\|acc_switch\|acc switch' /tmp/mitm_frames.log 2>/dev/null")
print(out[:5000] or "(not found in frames)")

# 5. MITM monitor 中搜索所有 '[*]' 连接关闭事件
sec("5. 所有连接关闭事件 [*]")
out = docker("grep '\\[*\\]' /tmp/mitm_monitor.log 2>/dev/null")
print(out[:3000] or "(none)")

# 6. 当前 MITM 监听状态
sec("6. MITM 监听器状态和连接")
out = docker("ss -tnp 2>/dev/null | grep -E '16000|mitm|python3'")
print(out[:2000])

# 7. 哪个进程在 56973 端口
sec("7. 端口 56973 是什么")
out = docker("ss -tlnp 2>/dev/null | grep 56973; echo '---'; ss -tnp 2>/dev/null | grep 56973")
print(out[:2000])

# 8. 当前 TCP 连接到 H3C 的详细状态
sec("8. uuplugin → H3C 当前连接")
out = docker("ss -tnp 2>/dev/null | grep -E '42022|16000' | head -10")
print(out[:2000])

# 9. utun 流量统计
sec("9. utun 流量")
out = docker("ip -s link show utun 2>/dev/null; echo '---'; cat /proc/net/dev 2>/dev/null | grep utun")
print(out[:2000])

# 10. 完整 ip rule show
sec("10. 完整 ip rule show")
out = docker("ip rule show 2>/dev/null")
print(out[:2000])

# 11. 完整 table 179 路由
sec("11. 完整 table 179 路由 (加速路由)")
out = docker("ip route show table 179 2>/dev/null")
print(out[:5000])

# 12. 所有 table 179 中 linkdown 路由数
sec("12. table 179 linkdown 统计")
out = docker("ip route show table 179 2>/dev/null | grep -c 'linkdown'; echo '---total---'; ip route show table 179 2>/dev/null | wc -l")
print(out[:1000])

# 13. 查看最近 uuplugin stderr (可能后来有输出)
sec("13. stderr 最新状态")
out = docker("wc -c /tmp/uuplugin_stderr.log 2>/dev/null; echo '---'; cat /tmp/uuplugin_stderr.log 2>/dev/null")
print(out[:3000])

# 14. MITM frames log 中搜索 "Device (0x06)"
sec("14. 所有 Device (0x06) 消息")
out = docker("grep 'Device ' /tmp/mitm_monitor.log 2>/dev/null")
print(out[:5000])

# 15. 查看 uuplugin 在 connect 之后做了什么 (看 Log 0x0A 消息)
sec("15. MITM 中所有 FORCE/FATAL 级别日志 (Log 0x0A)")
out = docker("grep 'FORCE\|FATAL' /tmp/mitm_frames.log 2>/dev/null | head -50")
print(out[:10000])

ssh.close()
print("\n\n=== 最终诊断完成 ===")

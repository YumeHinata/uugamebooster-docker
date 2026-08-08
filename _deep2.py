#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""深入分析 Part 2 — 修复编码，获取剩余关键数据"""
import paramiko, sys, io

# Fix Windows console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    out = stdout.read()
    err = stderr.read()
    return out.decode('utf-8', errors='replace').strip(), err.decode('utf-8', errors='replace').strip()

def sec(title):
    print(f"\n{'=' * 70}")
    print(title)
    print('=' * 70)

# ── 1. natflushd.sh 内容 ──
sec("1. natflushd.sh 内容")
out, err = docker("cat /tmp/natflushd.sh 2>/dev/null")
print(out[:3000] or "(not found)")

# ── 2. MITM monitor log — Connection #2 及之后 ──
sec("2. MITM monitor log - 从第80行开始")
out, err = docker("tail -n +80 /tmp/mitm_monitor.log 2>/dev/null")
print(out[:8000] or "(empty)")

# ── 3. MITM frames log — 后半部分 ──
sec("3. MITM frames log 后半部分")
out, err = docker("wc -l /tmp/mitm_frames.log 2>/dev/null; echo '---'; tail -n 60 /tmp/mitm_frames.log 2>/dev/null")
print(out[:8000] or "(empty)")

# ── 4. uuplugin 打开的文件描述符 ──
sec("4. uuplugin (PID 115) 文件描述符")
out, err = docker("ls -la /proc/115/fd/ 2>/dev/null")
print(out[:3000])
out, err = docker("ls /proc/115/fd/ 2>/dev/null | wc -l")
print(f"Total FDs: {out}")

# ── 5. guardian (PID 123) 文件描述符 ──
sec("5. guardian (PID 123) 文件描述符")
out, err = docker("ls -la /proc/123/fd/ 2>/dev/null")
print(out[:3000])

# ── 6. 查找谁打开了 /dev/net/tun ──
sec("6. 谁打开了 /dev/net/tun")
out, err = docker("for pid in 1 60 67 68 95 115 123; do echo \"=== PID $pid ===\"; ls -la /proc/$pid/fd/ 2>/dev/null | grep -E 'tun|dev|net' || echo '(no tun/dev fds)'; done")
print(out[:3000])

# ── 7. uuclearnat stub ──
sec("7. /usr/bin/uuclearnat 内容")
out, err = docker("cat /usr/bin/uuclearnat 2>/dev/null")
print(out[:2000] or "(not found)")

# ── 8. natflushd log ──
sec("8. natflushd 日志 (找natflushd的所有输出)")
out, err = docker("cat /tmp/natflushd.log 2>/dev/null; echo '==='; ls -la /tmp/natflushd* 2>/dev/null")
print(out[:5000])

# ── 9. 检查docker容器内 tcpdump - 查看实际连接 ──
sec("9. 检查当前活跃的 TCP 连接 (ss/netstat)")
out, err = docker("ss -tnp 2>/dev/null | head -20 || netstat -tnp 2>/dev/null | head -20")
print(out[:3000])

# ── 10. 检查 /etc/hosts ──
sec("10. /etc/hosts")
out, err = docker("cat /etc/hosts 2>/dev/null")
print(out[:2000])

# ── 11. 检查 uu.conf ──
sec("11. /opt/uu/conf/uu.conf")
out, err = docker("cat /opt/uu/conf/uu.conf 2>/dev/null")
print(out[:2000])

# ── 12. 检查 uuplugin 环境变量 ──
sec("12. uuplugin 环境变量 (从 /proc/115/environ)")
out, err = docker("cat /proc/115/environ 2>/dev/null | tr '\\0' '\\n' | sort")
print(out[:5000])

# ── 13. 检查 utun 设备和 table 354 ──
sec("13. utun 设备和 table 354")
out, err = docker("ip link show utun 2>/dev/null || echo 'no utun'; ip route show table 354 2>/dev/null; ip rule show | grep 354")
print(out[:2000])

# ── 14. 查看 uu_mitm_monitor.py 在 Connection #1 close 之后的行为 ──
sec("14. MITM: 查找 'closed' 关键字")
out, err = docker("grep -n 'closed\\|Connection #' /tmp/mitm_monitor.log 2>/dev/null")
print(out[:3000])

# ── 15. 查看全部 MITM frames log 文件大小和行数 ──
sec("15. MITM frames log 统计")
out, err = docker("wc -c /tmp/mitm_frames.log 2>/dev/null; wc -l /tmp/mitm_frames.log 2>/dev/null; echo '---'; head -5 /tmp/mitm_frames.log 2>/dev/null")
print(out[:3000])

# ── 16. 检查是否有任何 bridge 或 veth 相关 ──
sec("16. bridge/veth 状态")
out, err = docker("brctl show 2>/dev/null || echo 'brctl not found'; ip link show type bridge 2>/dev/null")
print(out[:2000])

ssh.close()
print("\n\n=== Part 2 完成 ===")

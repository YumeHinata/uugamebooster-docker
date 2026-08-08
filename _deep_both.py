#!/usr/bin/env python3
"""两设备深层诊断 - 为什么都有问题"""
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

# 1. tun164 状态 (212 用的)
sec("1. tun164 完整状态")
print(d("ip -d -s link show tun164 2>/dev/null || echo '(tun164 not found!)'"))
print("--- addr ---")
print(d("ip addr show tun164 2>/dev/null || echo '(no addr)'"))

# 2. tun164 存在性验证和流量
sec("2. /proc/net/dev 中 tun 设备流量")
print(d("cat /proc/net/dev | grep -E 'tun16|Inter|face'"))

# 3. 212 的完整 conntrack
sec("3. 212 所有 conntrack 连接")
out = d("conntrack -L -s 192.168.0.212 2>/dev/null | head -30")
print(out[:5000] if out else d("cat /proc/net/nf_conntrack 2>/dev/null | grep 'src=192.168.0.212' | head -30"))

# 4. 247 + 212 的虚假 IP (163.163.x) conntrack 全部
sec("4. 所有 163.163.x 连接状态")
print("=== ALL 163.163.x ===")
print(d("conntrack -L 2>/dev/null | grep '163.163' | head -20 || cat /proc/net/nf_conntrack 2>/dev/null | grep '163.163' | head -20"))

# 5. MITM 中 212 的错误
sec("5. MITM frames 中 212 的 FATAL/错误")
print("=== 212 main link closed ===")
print(d("grep '192.168.0.212.*main link closed' /tmp/mitm_frames.log 2>/dev/null | tail -5 || echo '(none)'"))
print("=== 212 FATAL (所有) ===")
print(d("grep '192.168.0.212.*FATAL' /tmp/mitm_frames.log 2>/dev/null | tail -5 || echo '(none)'"))

# 6. 代理隧道实际流量 (ss -t 看字节)
sec("6. 代理隧道连接状态 (带收发包数)")
print("=== All proxy connections (qemu-aarch64 to external IPs) ===")
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -E '6280|6987|6[0-9]{3}|10[0-9]{3}' | head -15"))
print("--- total tunnels ---")
print(d("ss -tnp 2>/dev/null | grep qemu-aarch64 | grep -v '127.0.0.1' | grep -v '16000' | wc -l"), "tunnels")

# 7. XU_ACC nft 表当前状态
sec("7. XU_ACC nft 表 (当前)")
print("XU_ACC_MAIN_nat:")
print(d("nft list table ip XU_ACC_MAIN_nat 2>/dev/null"))
print("XU_ACC_MAIN_mangle:")
print(d("nft list table ip XU_ACC_MAIN_mangle 2>/dev/null"))

# 8. MITM 完整连接生命周期 (所有 Connection)
sec("8. MITM 完整连接生命周期")
print(d("grep -E 'Connection #|READY|closed' /tmp/mitm_monitor.log 2>/dev/null | tail -20"))

# 9. 看 connectReq 10 分钟内的活动
sec("9. MITM frames 最近 30 行 (看实时活动)")
print(d("tail -30 /tmp/mitm_frames.log 2>/dev/null"))

# 10. 检查 tun163/164 包是否真的到了 uuplugin
sec("10. uuplugin 是否 recv 了 TUN 流量")
# 没法直接看，用 /proc/net/dev 对比
print("tun163 RX:", d("cat /proc/net/dev | grep tun163 | awk '{print $2}'"))
print("tun163 TX:", d("cat /proc/net/dev | grep tun163 | awk '{print $10}'"))
print("tun164 RX:", d("cat /proc/net/dev | grep tun164 | awk '{print $2}'"))
print("tun164 TX:", d("cat /proc/net/dev | grep tun164 | awk '{print $10}'"))

# 11. natflushd 最新
sec("11. natflushd 完整日志")
print(d("cat /tmp/natflushd.log 2>/dev/null | tail -30"))

# 12. 检查 212 是否仍然在加速列表中
sec("12. 当前活跃的设备加速")
print("--- ip rule 中所有设备专用规则 ---")
print(d("ip rule show | grep -E '192.168|lookup 1[7-9]|lookup 18'"))

# 13. 两个设备的加速代理是否同一组
sec("13. iptables nat PREROUTING 完整 (看所有设备)")
print(d("iptables -t nat -L PREROUTING -n -v 2>/dev/null"))

ssh.close()
print("\n\nDone.")

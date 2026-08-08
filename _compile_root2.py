#!/usr/bin/env python3
"""compile:0 根因 — nft 调用链 + 高级特性测试 + ld-musl 路径"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def host(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

def sec(t):
    print(f"\n{'='*65}")
    print(f"  {t}")
    print(f"{'='*65}")

# 1. nft 调用链 — 到底是谁
sec("1. nft 二进制调用链")
print("=== which nft ===")
print(d("which nft"))
print("=== file /usr/sbin/nft ===")
print(d("file /usr/sbin/nft"))
print("=== ls -la /usr/sbin/nft ===")
print(d("ls -la /usr/sbin/nft"))
print("=== 是否有 wrapper ===")
print(d("head -5 /usr/sbin/nft 2>/dev/null"))
print("=== /host/usr/sbin/nft 文件类型 ===")
print(d("file /host/usr/sbin/nft 2>/dev/null; file /host/sbin/nft 2>/dev/null"))

# 2. ld-musl 路径
sec("2. ld-musl 定位")
print(d("find / -name 'ld-musl*' -type f 2>/dev/null"))
print(d("find / -name 'ld-linux*' -type f 2>/dev/null | head -5"))
print(d("ls -la /lib/ld-musl* 2>/dev/null; ls -la /arm-root/lib/ld-musl* 2>/dev/null"))

# 3. 用文件测试 nft 高级特性
sec("3. nft 高级特性测试 (通过文件)")
# nat table
d("""cat > /tmp/_nft_test_nat.nft << 'NFTEOF'
table ip __NAT_TEST__ {
    chain __PREROUTING__ {
        type nat hook prerouting priority dstnat; policy accept;
    }
}
NFTEOF""")
print("=== NAT table test ===")
print(d("nft -f /tmp/_nft_test_nat.nft 2>&1; echo 'rc='$?; nft list table ip __NAT_TEST__ 2>&1 | head -5; nft delete table ip __NAT_TEST__ 2>&1"))

# set + interval
d("""cat > /tmp/_nft_test_set.nft << 'NFTEOF'
table ip __SET_TEST__ {
    set __IPSET__ {
        type ipv4_addr
        flags interval
    }
    chain __INPUT__ {
        type filter hook input priority 0; policy accept;
        ip saddr @__IPSET__ counter
    }
}
NFTEOF""")
print("=== SET test ===")
print(d("nft -f /tmp/_nft_test_set.nft 2>&1; echo 'rc='$?; nft list table ip __SET_TEST__ 2>&1 | head -10; nft delete table ip __SET_TEST__ 2>&1"))

# 4. XU_ACC 重建测试
sec("4. 手动重建 XU_ACC 表测试")
d("""cat > /tmp/_xuacc_test.nft << 'NFTEOF'
table ip XU_ACC_MAIN_nat {
    chain __PREROUTING__ {
        type nat hook prerouting priority dstnat; policy accept;
    }
}
table ip XU_ACC_MAIN_mangle {
    chain __PREROUTING__ {
        type filter hook prerouting priority mangle; policy accept;
    }
}
NFTEOF""")
print("=== 重建 XU_ACC ===")
print(d("nft delete table ip XU_ACC_MAIN_nat 2>&1; nft delete table ip XU_ACC_MAIN_mangle 2>&1; nft -f /tmp/_xuacc_test.nft 2>&1; echo 'rc='$?; nft list table ip XU_ACC_MAIN_nat 2>&1 | head -10"))

# 5. 检查 uuplugin 是否用了 host nft
sec("5. entry.sh 中 nft 相关逻辑")
print(d("grep -n 'nft\|ld-musl\|library-path\|/host' /entry.sh 2>/dev/null | head -30"))

# 6. Dockerfile 中 nft 相关
sec("6. Dockerfile 中 nft/ld-musl 相关")
print(d("cat /Dockerfile 2>/dev/null | head -5 || echo '(no Dockerfile in container)'; grep -n 'nft\|musl\|ld-\|library-path' /entry.sh 2>/dev/null | head -20 || echo '(not found)'"))

# 7. 容器内实际用的 iptables/nft 是哪个
sec("7. PATH 中 nft/iptables 优先级")
print(d("echo $PATH; echo '---'; type nft; type iptables"))

# 8. 测试 ld-musl 的正确调用
sec("8. ld-musl 正确路径测试")
# 先找 ld-musl
musl_path = d("ls /arm-root/lib/ld-musl-aarch64.so.1 2>/dev/null || ls /lib/ld-musl-aarch64.so.1 2>/dev/null || echo NOT_FOUND")
print(f"musl path: {musl_path}")
if musl_path != "NOT_FOUND":
    print("--- test with ld-musl ---")
    print(d(f"{musl_path} --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft --version 2>&1"))

# 9. uuplugin 自己的 nft 调用 — 检查 /tmp 中规则文件
sec("9. uuplugin 可能留下的 nft 规则文件")
print(d("find /tmp -name '*.nft' -o -name '*.rules' -o -name '*acc*' -o -name '*XU*' 2>/dev/null | head -20"))

# 10. conntrack 中 tun163 相关流量
sec("10. conntrack 中 tun163 关联流量")
print(d("conntrack -L 2>/dev/null | grep '163.163' | head -10 || cat /proc/net/nf_conntrack 2>/dev/null | grep '163.163' | head -10"))

# 11. 查看完整 ip rule + 每个 table 内容
sec("11. 所有 table 检查")
for t in [163, 164, 179, 180]:
    out = d(f"ip route show table {t} 2>/dev/null | head -3")
    count = d(f"ip route show table {t} 2>/dev/null | wc -l")
    print(f"  table {t}: {count} routes, sample: {out[:80]}")

ssh.close()
print("\n\nDone.")

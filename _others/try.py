import fafbseg
from fafbseg import flywire

# 你的神经元 ID
neuron_id = 720575940605102694

# ✅ 正确调用（去掉 min_weight）
partners = flywire.get_connectivity(neuron_id)

# ✅ 手动过滤突触数量（兼容所有版本）
partners = partners[partners['weight'] >= 3]  # 只保留 ≥3 个突触的连接

print("有效连接数：", len(partners))
print(partners.head())

# 为某个神经元 root ID 生成查看链接
url = fafbseg.flywire.encode_url(segments=[neuron_id])
print(url)
def trim_consecutive_same_roles(messages):
    """
    从列表末尾开始，删除连续相同role的所有元素，直到遇到不同role
    """
    if len(messages) < 2:
        return messages

    # 从后往前统计连续相同role的数量
    last_role = messages[-1]["role"]
    count_to_delete = 1  # 至少删除最后一个

    # 向前检查连续相同role
    for i in range(len(messages) - 2, -1, -1):
        if messages[i]["role"] == last_role:
            count_to_delete += 1
        else:
            break

    # 删除末尾连续相同role的所有元素
    messages[:] = messages[:-count_to_delete]
    return messages


# 测试数据
messages = [
    {"role": "user", "content": "1"},
    {"role": "assistant", "content": "<写真新13/拍摄地点1.jpg>"},
    {"role": "assistant", "content": "<写真新13/品牌理念1.jpg>"},
    {"role": "assistant",
     "content": "时光忆&顾奈 我是您的一对一旅拍定制师～ 我们店在📍北京📍杭州📍天津等各热门景点都可承接拍摄 可以拍摄写真+短视频\n宝子您是几个人拍呢 哪天拍呢"},
    {"role": "user", "content": "2"},
    {"role": "user", "content": "3"},
    {"role": "user", "content": "4"},
    {"role": "assistant", "content": "<写真新13/品牌理念1.jpg>"},
    {"role": "assistant", "content": "<写真新13/品牌理念1.jpg>"},
    {"role": "assistant", "content": "<写真新13/品牌理念1.jpg>"},
    {"role": "user", "content": "3"}
]

print("处理前:")
for idx, msg in enumerate(messages):
    print(f"{idx}: {msg['role']} - {msg['content'][:20]}...")

# 执行处理
trim_consecutive_same_roles(messages)

print("\n处理后:")
for idx, msg in enumerate(messages):
    print(f"{idx}: {msg['role']} - {msg['content'][:20]}...")
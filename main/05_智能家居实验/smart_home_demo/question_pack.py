"""第五章的问题包与房间状态：Notebook 与归档脚本共用这一份定义。

一次 /v1/systemone 请求带上全部六个问题。其中三个动作问题是「投机预判」：
不管指令是什么都先问；采纳哪一个由代码决定（见 Notebook 第 3 节）。
"""

HOME = {"rooms": ["living_room", "kitchen", "office", "bedroom", "entrance"],
        "current_state": {"coffee": False, "light_kitchen": True}}

TURN = {"turn_on": "打开/启动", "turn_off": "关闭/停止", "leave_unchanged": "保持现状"}

QUESTIONS = {
    "intent": {"type": "choice", "instructions": "这句指令的意图是什么？", "criteria": {
        "smart_home_command": "控制智能家居设备",
        "information_request": "与智能家居无关的通用知识问题",
        "smart_home_query": "询问设备当前状态"}},
    "is_compound": {"type": "noul", "instructions": "这条指令包含两个或以上互相独立的操作吗？"},
    "category": {"type": "choice", "instructions": "目标设备属于哪一类？", "criteria": {
        "lighting": "灯", "appliance": "家电（如咖啡机）", "lock": "门锁",
        "fan": "风扇", "speaker": "音响", "not_device_specific": "不涉及设备"}},
    "appliance_action": {"type": "choice", "instructions": "投机预判：家电应该怎样？", "criteria": TURN},
    "light_action": {"type": "choice", "instructions": "投机预判：灯应该怎样？", "criteria": TURN},
    "lock_action": {"type": "choice", "instructions": "投机预判：门锁应该怎样？",
                    "criteria": {"lock": "上锁", "unlock": "解锁", "leave_unchanged": "保持"}},
}

ACTION_QUESTIONS = ("appliance_action", "light_action", "lock_action")

# 四条示例指令各走一条分支：家电、灯、状态查询、复合指令。
UTTERANCES = ("把咖啡烧上", "打开客厅灯", "客厅灯开着吗", "关厨房灯，然后锁书房门")


def payload_for(utterance: str) -> dict:
    return {"state": {"utterance": utterance, "home": HOME}, "model": "jev-latest", "questions": QUESTIONS}

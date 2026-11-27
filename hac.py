from openai import OpenAI
import os, json, sys, subprocess

client = OpenAI(base_url="https://hack-contest.hse-hack-club.ru/v1", api_key=os.environ["API_KEY"])
model = "Qwen/Qwen3-Coder-Next"

def run_python(code: str) -> str:
    try:
        p = subprocess.run([sys.executable, "-c", code],
                           capture_output=True, text=True, timeout=10,
                           env={"PATH": os.environ.get("PATH", "")})  # без ключа
        return (p.stdout + p.stderr)[-4000:] or "(пустой вывод)"
    except subprocess.TimeoutExpired:
        return "Ошибка: превышено время 10 с"

tools = [{
    "type": "function",
    "function": {
        "name": "run_python",
        "description": "Выполняет код Python и возвращает вывод. Результат печатай через print.",
        "parameters": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
        },
    },
}]

messages = [
    {"role": "user", "content": "Напиши код на c++ который решает следущую задачу:"}
]

for step in range(10):
    prompt = input()
    if prompt == '0': break
    messages.append({"role": "user", "content": prompt})
    r = client.chat.completions.create(model=model, messages=messages, tools=tools, max_tokens=2048)
    msg = r.choices[0].message
    messages.append(msg.model_dump(exclude_none=True))
    if not msg.tool_calls:
        print(msg.content)
        break
    for call in msg.tool_calls:
        try:
            result = run_python(**json.loads(call.function.arguments))
        except Exception as e:
            result = f"Ошибка вызова: {e}"
        print(f"[шаг {step}] {result[:200]}")
        messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

# from openai import OpenAI
# import os
# client = OpenAI(base_url="https://hack-contest.hse-hack-club.ru/v1", api_key=os.environ["API_KEY"])
# r = client.chat.completions.create(
#     model="Qwen/Qwen3-Coder-Next",
#     messages=[{"role": "user", "content": "Найди контртест…"}],
#     max_tokens=2048)
# print(r.choices[0].message.content)


from openai import OpenAI
import os, json, sys, subprocess
from pathlib import Path

client = OpenAI(base_url="https://hack-contest.hse-hack-club.ru/v1", api_key=os.environ["API_KEY"])
model = "Qwen/Qwen3-Coder-Next"

def run_python(code: str) -> str:
    try:
        p = subprocess.run([sys.executable, "-c", code],
                           capture_output=True, text=True, timeout=10,
                           env={"PATH": os.environ.get("PATH", "")})
        return (p.stdout + p.stderr)[-4000:] or "(пустой вывод)"
    except subprocess.TimeoutExpired:
        return "Ошибка: превышено время 10 с"

ALLOWED_DIRS = [Path(d).resolve() for d in ("ans", "5_task", "wrong_ans")]

def read_file(path: str) -> str:
    candidates = [Path(path).resolve()] + [(d / path).resolve() for d in ALLOWED_DIRS]

    for file in candidates:
        if not any(file.is_relative_to(d) for d in ALLOWED_DIRS):
            continue
        if file.name.lower().startswith(".env"):
            return "Ошибка: этот файл читать запрещено"
        if file.is_file():
            text = file.read_text(encoding="utf-8", errors="replace")
            if len(text) > 1000000:
                return text[:1000000] + "\n...[файл обрезан]"
            return text or "(файл пуст)"

    return f"Ошибка: файл {path} не найден в разрешённых папках"

def write_in_file(path: str, content: str) -> str:
    base = Path("ans").resolve()
    file = (base / path).resolve()
    if not file.is_relative_to(base):
        return "Ошибка: запись только в папку ans"
    if file.suffix != ".in":
        return "Ошибка: имя файла должно заканчиваться на .in"
    if not content.endswith("\n"):
        content += "\n"
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    return f"Сохранено: {path}, строк: {content.count(chr(10))}"

tools = [
    {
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
    },
    {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Читает текстовый файл из папок ans, 5_task, wrong_ans. Аргумент path: например tests/1.in или solution.py",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    },
    {
    "type": "function",
    "function": {
        "name": "write_in_file",
        "description": "Сохраняет входные данные теста в файл .in. Передавай только данные в формате из условия, без пояснений и markdown.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Имя файла, например test.in"},
                "content": {"type": "string", "description": "Полное содержимое теста"},
            },
            "required": ["path", "content"],
        },
    },
    }

]

messages = [
    {"role": "system", "content": "Необходимо найти для кода контртест на поставленную задачу, далее идет условие задачи, верное ее решение и решение, для которого надо найти контртест."
    " Соблюдай порядок проверки указанный ниже."},
    {"role": "system", "content": "Для посика ошибки в файле используй: "
    "-Ограничение в задании,  проверяй пограничные заначения"
    "-Основывыйся на верное решение и сверяй логику"
    "-Сравни проверямое решение с верным"
    "-Проверяй решения c предыдущих заданий в папке ans, исполбзуя функцию read_file, и сравнивай текущее решение с другими из папки 5_task , используя функцию read_file все решения: 5-1.py 5-2.py 5-3.py 5-4.py 5-5.py"
    "-Предположения на ошибочные выводы сравнивай с правильным решением, предположения с ошибкой времени исполнения или превышением лимитов проверяй"
    "-Решения основанные на превышении времени проверяй в полседнюю очередь."
    "-Каждое свое решение сверяй с уже существующими решениями в папке wrong_ans используя функцию read_file из папки wrong_answers, если решение в папке совпадает с твоим, меняй идею контртеста."
    "-Ты можешь сохранять только верные и проверенные решения и только в папку ans"},
    {"role": "system", "content": "Тебе доступны папки и файлы в них: `5_task` - файлы с условием задачи и сами решения| `ans` - верные решения предыдущих задач, туда сохранять итоговое решение| `wrong_ans` - ошибочные решения этой же задачи"},
    {"role": "system", "content": "Готовые контр примеры зыписывай в файл используя функцию write_in_file файлы создавай с названием `название ошибочного файла(без расширения)`.in расширение обязательно .in"},
    {"role": "user", "content": "Прочитай условие задачи из файла task.txt, верное решение из файла 5-correct.py и решение с ошибкой из файла 5-3.py. Опиши задачу, найди контрпример согласно инструкции. Проверь получившийся пример с решением из папки wrong_ans, если они совпадают, меняй контрпример."}
]

functions = {"run_python": run_python, "read_file": read_file, "write_in_file": write_in_file}

for step in range(500):
    r = client.chat.completions.create(model=model, messages=messages, tools=tools, max_tokens=2048)
    msg = r.choices[0].message
    messages.append(msg.model_dump(exclude_none=True))
    if not msg.tool_calls:
        print(msg.content)
        break
    for call in msg.tool_calls:
        name = call.function.name
        try:
            args = json.loads(call.function.arguments)
            result = functions[name](**args)
        except Exception as e:
            result = f"Ошибка вызова: {e}"
        print(f"[шаг {step}] {result[:200]}")
        messages.append({"role": "tool", "tool_call_id": call.id, "content": result})




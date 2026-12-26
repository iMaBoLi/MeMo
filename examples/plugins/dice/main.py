import json
import random
import sys

request = json.load(sys.stdin)
args = request.get("args", {})
count = max(1, min(20, int(args.get("count", 1))))
sides = max(2, min(1000, int(args.get("sides", 6))))
print(json.dumps({"result": [random.randint(1, sides) for _ in range(count)]}))

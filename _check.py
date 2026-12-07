data = open("nanocode.py", "rb").read()
print("CRLF:", data.count(b"\r\n"), "LF:", data.count(b"\n"))
lines = data.decode("utf-8").splitlines()
for i in range(200, min(250, len(lines))):
    print(i + 1, lines[i])

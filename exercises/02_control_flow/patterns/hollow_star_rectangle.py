# ******
# *    *
# *    *
# *    *
# ******

height = 5
width = 6
border = "*" * width
middle = "*" + " " * (width - 2) + "*"

print(border)
for row in range(height - 2):
    print(middle)
print(border)

# *********
# **** ****
# ***   ***
# **     **
# *       *
# **     **
# ***   ***
# **** ****
# *********

half_height = 5
width = 2 * half_height - 1

for row in range(width):
    distance_from_border = min(row, width - row - 1)
    if distance_from_border == 0:
        print("*" * width)
    else:
        edge = "*" * (half_height - distance_from_border)
        gap = " " * (2 * distance_from_border - 1)
        print(edge + gap + edge)

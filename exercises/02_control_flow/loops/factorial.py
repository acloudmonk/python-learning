# Compare two ways to calculate the factorial of a non-negative integer.

try:
    number = int(input("Enter a non-negative integer: "))
except ValueError:
    print("Please enter a non-negative integer.")
else:
    if number < 0:
        print("Please enter a non-negative integer.")
    else:
        result = 1
        for factor in range(1, number + 1):
            result *= factor
        print("Factorial using a for loop:", result)

        result = 1
        factor = 1
        while factor <= number:
            result *= factor
            factor += 1
        print("Factorial using a while loop:", result)

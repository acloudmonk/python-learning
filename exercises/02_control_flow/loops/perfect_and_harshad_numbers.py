# A perfect number equals the sum of its proper divisors, such as 6 = 1 + 2 + 3.
# A Harshad number is divisible by its digit sum, such as 18 / (1 + 8) = 2.

try:
    number = int(input("Enter a positive integer: "))
except ValueError:
    print("Please enter a positive integer.")
else:
    if number <= 0:
        print("Please enter a positive integer.")
    else:
        divisor_sum = 0
        for divisor in range(1, number):
            if number % divisor == 0:
                divisor_sum += divisor
        print("Perfect (using a loop):", divisor_sum == number)

        divisors = [divisor for divisor in range(1, number) if number % divisor == 0]
        print("Perfect (using a comprehension):", sum(divisors) == number)

        digit_sum = 0
        remaining = number
        while remaining:
            remaining, digit = divmod(remaining, 10)
            digit_sum += digit
        print("Harshad:", number % digit_sum == 0)

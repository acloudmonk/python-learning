"""Check whether an integer reads the same forwards and backwards."""


def is_palindrome(number: int) -> bool:
    """Return whether a non-negative integer equals its digit reversal."""
    if number < 0:
        return False

    remaining = number
    reversed_number = 0
    while remaining:
        remaining, digit = divmod(remaining, 10)
        reversed_number = reversed_number * 10 + digit

    return number == reversed_number


def main() -> None:
    try:
        number = int(input("Enter an integer: "))
    except ValueError:
        print("Please enter a valid integer.")
        return

    if is_palindrome(number):
        print("Number is Palindrome")
    else:
        print("Number is not Palindrome")


if __name__ == "__main__":
    main()

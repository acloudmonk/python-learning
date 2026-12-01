"""Run a calculator that maps menu choices to arithmetic functions."""


def add(num1: float, num2: float) -> float:
    return num1 + num2


def subtract(num1: float, num2: float) -> float:
    return num1 - num2


def multiply(num1: float, num2: float) -> float:
    return num1 * num2


def divide(num1: float, num2: float) -> float:
    return num1 / num2


def main() -> None:
    operations = {
        "1": add,
        "2": subtract,
        "3": multiply,
        "4": divide,
    }

    while True:
        print("Menu:")
        print("1. Add")
        print("2. Subtract")
        print("3. Multiply")
        print("4. Divide")
        print("5. Exit")
        choice = input("Enter your choice: ").strip()

        if choice == "5":
            print("Exiting the program...")
            break

        operation = operations.get(choice)
        if operation is None:
            print("Invalid choice! Please enter a number between 1 and 5.")
            continue

        try:
            num1 = float(input("Enter the first number: "))
            num2 = float(input("Enter the second number: "))
            result = operation(num1, num2)
        except ValueError:
            print("Please enter valid numbers.")
        except ZeroDivisionError:
            print("Cannot divide by zero.")
        else:
            print("The result is:", result)


if __name__ == "__main__":
    main()

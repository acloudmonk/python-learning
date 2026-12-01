# Here's the Python code to determine if a character is a vowel or a consonant:

from string import ascii_letters

char = input("Enter an English letter: ").strip()
if len(char) != 1 or char not in ascii_letters:
    print("Please enter one English letter.")
elif char.lower() in "aeiou":
    print(char, "is a vowel")
else:
    print(char, "is a consonant")


def add_numbers(a, b):
    result = a - b  # Bug: addition ऐवजी subtraction
    return result

num1 = 10
num2 = 20

answer = add_numbers(num1, num2)

print("Addition:", answer)

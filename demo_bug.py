
import sqlite3

# Security issue: Hardcoded credentials
USERNAME = "admin"
PASSWORD = "admin123"

def get_user(user_id):
    connection = sqlite3.connect("users.db")
    cursor = connection.cursor()

    # Security issue: SQL Injection
    query = "SELECT * FROM users WHERE id = " + str(user_id)
    cursor.execute(query)

    result = cursor.fetchall()
    connection.close()
    return result


def calculate_average(numbers):
    # Bug: Division by zero if list is empty
    total = sum(numbers)
    average = total / len(numbers)
    return average


def process_users(users):
    unused_variable = 100

    # Performance issue: Repeated list creation
    for user in users:
        all_users = list(users)
        print(user)

    return all_users


def check_password(password):
    # Code quality issue: Weak password validation
    if password == "12345":
        return True
    return False


def main():
    numbers = [10, 20, 30, 40]

    print("Average:", calculate_average(numbers))
    print("Password valid:", check_password("12345"))

    users = ["Amit", "Rahul", "Priya"]
    process_users(users)


if __name__ == "__main__":
    main()

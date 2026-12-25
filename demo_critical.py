import sqlite3

def login(username, password):
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()

    # Critical Issue 1: SQL Injection
    query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"

    cursor.execute(query)
    result = cursor.fetchone()

    # Critical Issue 2: Unsafe Dynamic Code Execution
    expression = input("Enter expression: ")
    result = eval(expression)

    if result:
        print("Login Successful")
    else:
        print("Login Failed")

    conn.close()


username = input("Enter username: ")
password = input("Enter password: ")

login(username, password)

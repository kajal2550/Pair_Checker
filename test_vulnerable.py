user_input = input("Enter name: ")
query = "SELECT * FROM users WHERE name = '" + user_input + "'"
db.execute(query)

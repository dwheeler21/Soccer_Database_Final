import argparse
from dataclasses import dataclass

# Define a data class to hold user info
@dataclass
class User:
    name: str
    age: int
    city: str = "Unknown"

    def is_adult(self) -> bool:
        return self.age >= 18

    def greet(self) -> str:
        return f"Hello, my name is {self.name} from {self.city}."

# Function to print user details
def print_user_info(user: User, verbose: bool):
    print(user.greet())
    print(f"Age: {user.age}")
    print("Status:", "Adult" if user.is_adult() else "Minor")
    if verbose:
        print("Verbose mode: Additional debugging or logging info can go here.")

# Main function to parse arguments and run logic
def main():
    parser = argparse.ArgumentParser(description="Create and display a user profile.")

    parser.add_argument('--name', type=str, required=True, help='User name')
    parser.add_argument('--age', type=int, required=True, help='User age')
    parser.add_argument('--city', type=str, default='Unknown', help='City of residence')
    parser.add_argument('--verbose', action='store_true', help='Enable verbose output')

    args = parser.parse_args()

    # Create a User instance using the data class
    user = User(name=args.name, age=args.age, city=args.city)

    # Print user info
    print_user_info(user, args.verbose)

if __name__ == "__main__":
    main()

import os
from admin import check_admin_login, admin_menu
from guest import create_request
from storage import load_records


# Keep JSON files in the same folder as this Python file.
script_directory = os.path.dirname(os.path.abspath(__file__))
records_file = os.path.join(script_directory, "records.json")
admin_file = os.path.join(script_directory, "admin_info.json")

# Load saved records when the program starts.
records = load_records(records_file)


# Main menu loop repeats until the user chooses exit.
while True:
    print("=" * 60)
    print("WATER RELIEF TICKETING SYSTEM".center(60))
    print("=" * 60)
    print("\n[1] Guest Access (Create Request)",
              "\n[2] Admin Access",
              "\n[3] Exit")
    print("!Note: Option 2 Requires Administrative Access")
    service = input("\nPlease Choose a Service: ").strip()

    if service == "1":
        create_request(records, records_file)
        # Ask the user if they want to create another request
        while True:
            another_request = input("\nWould you like to create another request? (Y/N): ").strip().upper()
            if another_request == "Y":
               print(" ")
               create_request(records, records_file)
            elif another_request == "N":
                break
            else:
                print("Invalid input. Please enter 'Y' or 'N'.")
                
                
    elif service == "2":
        if check_admin_login(admin_file):
            admin_menu(records, records_file)
    elif service == "3":
        print("Thank you for using Water Relief Ticketing System")
        print("Program Terminated")
        break
    else:
        print("Invalid Input. Please try again")

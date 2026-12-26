"""A desktop window that asks Conscientia's File Reader part a question about one file."""

import customtkinter as ctk

import conscientia_client

main = ctk.CTk()
main.title("Ask a file")
main.geometry("560x420")

question = ctk.CTkEntry(master=main, placeholder_text="Question", width=520)
question.pack(padx=20, pady=(20, 8))

file_path = ctk.CTkEntry(master=main, placeholder_text="File in the Conscientia workspace, such as notes.txt", width=520)
file_path.pack(padx=20, pady=8)

run_button = ctk.CTkButton(master=main, text="Ask")
run_button.pack(padx=20, pady=8)

answer = ctk.CTkTextbox(master=main, width=520, height=220)
answer.pack(padx=20, pady=(8, 20))

run_button.configure(command=lambda: conscientia_client.run_part(
    "file-reader", question=question, value=file_path, output=answer, button=run_button))

main.mainloop()

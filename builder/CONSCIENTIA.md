# PyUIBuilder with Conscientia

This is PaulleDemon's PyUIBuilder with a connection to Conscientia. The original license files still apply: the
canvas and code generator are for non-commercial use.

1. Start Ollama and Conscientia (`python server.py` in the folder above this one). That starts the builder too.
2. When the window says `Builder: ready`, open http://localhost:3000.

To run the builder on its own, run `npm install` once in this folder, then `npm run start:conscientia`.

- The **squad menu** at the top left lists your Conscientia squads. **Test squad** runs the chosen one and shows its
  progress and result. The customtk and tkinter menu is at the top right.
- **Test runs** lists the runs of every squad, also after a restart. Start a run there, follow it, stop it, run the same request
  again or delete it. **Delete all** deletes the runs in the list that have ended; choose a squad first to delete only its runs. Conscientia runs one squad at a time, so the others wait. The number on the button counts the runs that
  are waiting or running. **Show on the drawing** opens the run's squad with the data that went over its arrows. Conscientia
  keeps the newest 300 runs.
- **Run Inspector** opens a run in Conscientia's Run Inspector, in its own browser tab. The button is in **Test runs** and next to
  **Run** and **Stop** wherever a squad is tested.
- **Window** and **Squad** switch between designing a GUI and designing a squad.
- **Parts** lists your Conscientia parts. Drag one onto the window. It becomes a chat: the part answers each message by itself,
  without the earlier ones. A file or folder has a **Browse** button, and knowledge branches and documents have a list. Results are
  shown as cards: passages with their source, pages and files with a button to open them, and a colored verdict for a code review.
  The example of a result on the canvas is not part of the window. To change what a part is told, make a copy of it on the Squad screen (**Look inside**).
- **Chat agent**, the first of the **Widgets**, is a conversation with an agent of your own (customtk only). Click it to set its
  **Instructions**, **Tools**, folder and model. **Open large** shows these settings in a big window.
- **File Manager**, also in **Widgets** (customtk only), shows the files of one folder at the left or right side of the window. There
  you can open, create, rename and delete files. Deleting asks first and can't be undone. **Side panel: Off** lets you place it anywhere.
- Clicking a file hands it to the first chat agent or file part of the window, or the one chosen under **Send the clicked file to**.
  That one then works in the same folder. A chat agent needs a tool that reads files, such as `read_file`.
- These widgets work with a chat agent or part in the same window (customtk only). Their settings say which one:
  - **File picker** hands it one file of the computer. **Search box** sends it what was typed, with a text of yours in front.
  - **Step checklist** sends it your steps one by one, each after the one before it is answered, and stops when one fails.
  - **Progress bar** shows that it is working and for how long. It can only say how far it is while a Step checklist runs.
  - **Save result** is a Button that saves the last answer as a file. **Save conversation** is another action for a Button.
- **Image gallery** shows the images of a folder, and **Audio player** plays its sounds. The player needs the library `pygame-ce`.
  Both look again after each answer, so a file that an agent made appears by itself.
- **Button** does what you choose under **When pushed** (customtk only): send a chat agent or part a message you wrote, start a new
  chat, stop it, open, rename, delete or create files in the File Manager, open a web page, close the window, or run a part with
  your own boxes. **Which one** names the widget it works on. A button with something missing says so and does nothing.
- **Tools** lists what a chat agent can use. Drop a tool on the agent or in its **Tools** box, or choose one there. The model
  decides when to use a tool, and a small model may skip one it needs. A model that takes few tools gets the first ones.
- Tools marked **Asks you first** can change something. The agent waits for **Allow** before each use, also in the exported window.
- **Try it** runs the agent on one message and shows the outcome next to the one before your last change. **Add to instructions**
  adds the message to the instructions. To have a longer conversation, use **Preview**.
- **Files** sets the folder that Conscientia reads files from. It changes the same setting as Conscientia's own File Manager.
- **Steps** shows the steps Conscientia runs inside a squad, and their code.
- **Save** keeps the window under its name in `library/windows/`, with the uploaded files. **Designs** opens, deletes or starts one.
  The design that was open comes back when the page is loaded again. A red dot on Save means there are unsaved changes, and those are
  lost on a reload. Deleted and replaced designs move to `library/.trash`.
- **Preview** runs the window as a real Python app on this computer, and opens it again about two seconds after each change to
  the design. It uses the Python that runs Conscientia, so that one needs `customtkinter`. If something is missing, the builder
  shows the command that installs it.
- The two **A** buttons change the text size of the side panels, which keep their size on the screen. The moon turns on night mode. The browser remembers both. The
  window on the canvas keeps its own colors, because those are what the exported window looks like.
- **Export code** downloads the window as Python. Run `pip install -r requirements.txt`, then `python main.py`.

## The Squad screen

- **Delete squad** moves the open squad's folder to `library/.trash`. To get it back, move the folder to `library/squads` and take
  the date off its name. `code-squad` and `rag-squad` come with Conscientia and can't be deleted.
- Drag parts, steps and agents onto the drawing. Drop a tool on an agent. Drag from the dot on a box to another box to connect them.
- Every box says if it is a part (code lists the options, an agent picks), a step (code, no prompt) or an agent (your own prompt), and what it does, with **In** for what goes in and **Out** for what comes out. Click a box to see an
  example of both, where the data comes from and goes to, and which other boxes would fit.
- A part shows two lines with its symbol, code + agent: what its **code** lists and what its **agent** decides. Its **Prompt** tab and
  **Look inside** explain the code line by line as simplified Python (`code_steps`), and show an example of the choices code gives the agent, the prompt it chooses with and an example answer. The example
  comes from the part's saved `normal` test, so it needs no model. The two lines are `code_job` and `model_choice` in `agent.yaml`.
- While you drag from a dot, each box is marked ✓ (fits), ! (runs, but check it) or ✕ (doesn't fit). Hold the arrow over a box to
  read why.
- **Code**, **In** and **Out** on a box open its details. The Lead has **Description** and **Steps**.
- **Prompt** on a box opens it in Conscientia's Squad Prompt Starter, in a window of its own. The drawing is saved first. Saving in
  that window shows the new squad in the drawing. Allow pop-ups if the window doesn't open.
- For a part, the Squad Prompt Starter has **Setup**, **Build** and a third tab, **Code's job & choice**, with what code does, an example
  of what the agent gets, and its answer. In **Setup** you can change the name, role, description and the skills that guide the choice. The
  tools are only shown, because code calls them and not the agent.
- **Question from the Lead** in a part's **Setup** is what the Lead asks it. It is the same text as in the Lead's prompt (under "Questions for
  the parts", or the part's own step when the Lead has **Steps**), so changing one changes the other. The Lead's **Setup** lists them all.
- A part that comes with Conscientia stays as it is. Your changes are saved in your own copy, such as My Web Searcher, which takes the part's
  place in this squad. Changing your copy again changes it for every squad that uses it.
- A box that uses files has a **Folder** in its side panel. Paste a Windows path or choose **Browse**. Left empty, it uses the
  folder set in **Files**. A tool of an agent can have its own folder. A box can't reach anything outside its folder.
- **Lead's lines** shows the lines from the Lead to every box. Selecting the Lead or a box shows them too.
- The magnifier on a part, step or tool, or **Look inside** in its side panel, opens a large window with its stages in order,
  which ones are code and which one asks the model, the file behind each stage, and what uses it. The code and what the model is
  told show at once. **Code** and **Model** hide them or show them again. Press Escape or choose **Close** to go back.
  Under a part's tools, **Calls log** lists each Python function it called in the run on the screen, or else in its last ended
  run: if it worked, why it failed, what it was given and what it returned.
- Parts that come with Conscientia can't be changed. **Make a copy** makes one that can: change a file and choose **Save**. A change
  that would stop the part from loading is refused, and the tests saved with the part run after each save.
- A copy is a folder in `library/agents`. **Delete** moves it to `library/.trash`. It is refused while something uses the copy.
- **RAG** shows RAG-Memory, which Conscientia finds and connects to: whether it runs, its branches, and a search to try. You can
  start it, open the RAG Manager, index a branch and add a folder of documents. Choose the branch of a squad in the squad's own side
  panel. If RAG-Memory is somewhere other than `C:\Rag-memory`, set `rag_folder` in Conscientia's `path_change/paths.json`.
- Drag the border of the panel at the right (**Details**) or at the bottom (**Test run**) to change its size. **Open large** shows
  it over the whole screen, and so does a double-click on a box. Escape closes it.
- **Memory** adds a module that gives one box memory: an agent, part or step, or the Lead. Drag between the module and the box, in
  either direction. The connection is one soft band without an arrow, and the box gets a memory badge. Connect the module to another
  box to move it there. A box has one module at most.
- Each time the box works, its module gets a card: the data that went in and the data that came out, each with its type, such as web
  addresses. Open a card for exact copies.
- An agent or the Lead reads its last result before it works again, later in the same run or in the next one. The work of parts and
  steps is only held. A task that failed is held but not read.
- Memories are separate until you join them: tick **All memories** or some of them under **Connection**. The drawing doesn't show it. Agents and the Lead then read the last result of every joined memory. Each keeps its own cards.
- Click a module to read, search, pin and delete its cards, and to **Compare** two runs. **Connection** sets the box and how many
  runs the module holds. Pinned cards stay, and are always used. **Every run** stops at 200 cards.
- **Without memory**, next to **Run**, makes one run that neither uses nor fills the modules.
- The cards are in `.memory-cards.json` in the squad's folder. They are not in git, and move along with the folder when the squad is
  deleted. Removing a module deletes its cards when you save.
- **Buffer** holds what one or more boxes hand on until the next boxes need it. Click an arrow and choose **Put a buffer here**, or
  add one and drag arrows into and out of it. The Lead doesn't call it and no model runs it, so it adds no step to a run.
- **Settings** says how the content is organized: one section for each file or result, split at headings, or split into pieces of
  8,000 characters. To let an agent organize it, put the agent before the buffer and tell it to write a heading above each part.
- A step or a part gets the sections one by one. An agent gets all the text up to the buffer's limit. Above it, the agent gets a
  list and opens the sections it needs, or a share of each section. If it opens none, it is asked again with a share of each.
- **Shape** gives steps and parts the kind of data they take: web addresses, file names or searches picked out of text, or
  passages, quotes and addresses written as text. Plain code does it, so it only finds what is in the text. Only files that
  exist in the next box's folder are passed on. When there is nothing for the next box, its task stops and says so. **As it came
  in** switches it off. A red arrow means that no shape fits.
- **Held** shows the sections. Read, download, save and delete them there. The next run replaces the sections that are not saved.
  Later runs use the saved ones too.
- **Last test** shows what each box after the buffer really got: the list or the text, and the sections an agent opened under
  **Tool calls**.
- The sections are in `.buffers.json` in the squad's folder. They are not in git. Removing a buffer deletes them when you save.
- Click an arrow to see what goes in and out. Green works, orange is not guarded, red will break.
- After a test run each arrow also shows the real data. **To check** marks numbers, addresses, file names and quotes that are in
  none of the data the model was given. Words that only reword the data are not checked.

An exported window with a part or a chat agent needs Conscientia and Ollama to be running.

If Conscientia is not at `http://127.0.0.1:8000`, set `CONSCIENTIA_URL` before starting the builder and the exported window.

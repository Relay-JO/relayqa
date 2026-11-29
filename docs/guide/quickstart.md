# Quickstart

For a newcomer with Docker: from the install line to your first recorded result, in five steps. The examples use a
made-up product, "Corner shop".

You need Docker (Docker Desktop, or Docker Engine with compose), running. `docker info` answers when it is.

## 1. Install the tool and create the first account

Run one line. It installs the latest tool version in the folder `relayqa` in your home folder.

<!--@include: ../parts/install-lines.md-->

The browser opens <http://127.0.0.1:8765> on **First run**, and the terminal prints the setup code. Type the code, your
name, your email and a password of 8 characters or more, then press **Create account**.

**Success check:** the tool opens, signed in, on the admin's **Projects** page.

## 2. Create a project

1. Open **My projects** in the top bar and press **New project**.
2. Type the **Project name**, `Corner shop`, and **Its code in the address**, `corner-shop`. Press **Create**.
3. On **Project settings**, type an environment the product runs on, such as `Chrome`, and press **Add**.
4. Press **Next** twice, then **To the project**.

![The new project form on "My projects", here on a tool that already holds projects](../public/screenshots/quickstart-new-project-light.png)

**Success check:** the top bar names **Corner shop** and reads **No running round**.

## 3. Write a check

A check is one thing a person verifies by eye.

1. Open **Library** and press **New section**. Type the **Name**, `Cart`, and the **Code prefix**, `CRT`. Press
   **Save**.
2. Press **Check**.
3. Type what is checked: `The quantity field's limit`.
4. Under **What to do**, type `Add an item to the cart and type 21 in its quantity field.`
5. Under **Expected outcome**, type `The field keeps 20 at most and says why.`
6. Press **Save**.

**Success check:** a message says **Saved CRT-001**, and the check shows in the section.

## 4. Start a round

A round is one pass over the checks, on one build and one environment.

1. Open **Releases** and press **Start rounds**.
2. Type the **Build** you check, such as `2.3.0`, and tick `Chrome` under **Environments**.
3. Press **Start**.

**Success check:** the top bar reads **Round 1 · Chrome**.

## 5. Record a result

1. Press **Round 1 · Chrome** in the top bar, then the tile `001`.
2. Press **Take it**: the check moves to your queue.
3. Try the check on your product. Say it accepted 21: press **Fail**, pick **Major**, and write what you saw under
   **Your note**.
4. Press **Save and exit**.

**Success check:** a message says **Saved CRT-001 · Fail** and **opened BUG-001**, and **Tickets** counts 1. The fail
opened a ticket by itself, with the steps to reproduce.

## Common problems

| What you see | Check first |
|---|---|
| `docker` prints a connection error | Docker is running: wait until `docker info` answers, then run the line again |
| "port is already allocated" | Something else uses port 8765: [set `RELAYQA_PORT`](./install#first-install) before the line |
| You lost the setup code | In the tool's folder, run `docker compose exec app cat /data/setup-code.txt` |
| "No round running" on a check | Start a round (step 4) |
| "Take the check to record its result." | Press **Take it** on the check (step 5) |
| No ticket after you saved | Only a **Fail** or a **Note** opens a ticket |

## Next steps

- [Tutorial](./tutorial): the whole cycle, from a check to a ticket an agent fixes.
- [How the tool works](./how-the-tool-works): projects, rounds, tickets and pools.
- [Install and the first project](./install): invite your team.

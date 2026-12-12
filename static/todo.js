"use strict";

const form = document.querySelector("#todo-form");
const nameInput = document.querySelector("#item-name");
const descriptionInput = document.querySelector("#item-description");
const list = document.querySelector("#todo-list");
const emptyMessage = document.querySelector("#todo-empty");
const itemCount = document.querySelector("#todo-count");
const statusMessage = document.querySelector("#todo-status");
const itemIdInput = document.querySelector("#item-id");
const itemUuidInput = document.querySelector("#item-uuid");
const itemHashInput = document.querySelector("#item-hash");

function addItem(itemName, itemDescription, metadata) {
  const item = document.createElement("li");
  item.className = "todo-item";

  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.setAttribute("aria-label", `Mark ${itemName} as complete`);
  checkbox.addEventListener("change", () => {
    item.classList.toggle("is-complete", checkbox.checked);
  });

  const content = document.createElement("div");
  content.className = "todo-item-content";

  const title = document.createElement("strong");
  title.textContent = itemName;

  const description = document.createElement("p");
  description.textContent = itemDescription;

  const details = document.createElement("p");
  details.className = "todo-item-meta";
  details.textContent = `ID: ${metadata.itemId} | UUID: ${metadata.itemUuid} | Hash: ${metadata.itemHash}`;

  const removeButton = document.createElement("button");
  removeButton.className = "todo-remove";
  removeButton.type = "button";
  removeButton.textContent = "Remove";
  removeButton.setAttribute("aria-label", `Remove ${itemName}`);
  removeButton.addEventListener("click", () => {
    item.remove();
    updateCount();
  });

  content.append(title, description, details);
  item.append(checkbox, content, removeButton);
  list.prepend(item);
}

function updateCount() {
  const count = list.children.length;
  itemCount.textContent = `${count} ${count === 1 ? "item" : "items"}`;
  emptyMessage.hidden = count > 0;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const itemName = nameInput.value.trim();
  const itemDescription = descriptionInput.value.trim();
  if (!itemName || !itemDescription) {
    return;
  }

  const submitButton = form.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  statusMessage.textContent = "";

  try {
    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { Accept: "application/json" },
    });
    const result = await response.json();

    if (!response.ok) {
      statusMessage.textContent = result.error || "Could not save the item.";
      statusMessage.classList.add("is-error");
      return;
    }

    addItem(itemName, itemDescription, result.item);
    itemIdInput.value = result.item.itemId;
    itemUuidInput.value = result.item.itemUuid;
    itemHashInput.value = result.item.itemHash;
    form.reset();
    nameInput.focus();
    statusMessage.textContent = result.message;
    statusMessage.classList.remove("is-error");
    updateCount();
  } catch {
    statusMessage.textContent = "Could not reach the server. Please try again.";
    statusMessage.classList.add("is-error");
  } finally {
    submitButton.disabled = false;
  }
});

"use strict";

const form = document.querySelector("#todo-form");
const nameInput = document.querySelector("#item-name");
const descriptionInput = document.querySelector("#item-description");
const list = document.querySelector("#todo-list");
const emptyMessage = document.querySelector("#todo-empty");
const itemCount = document.querySelector("#todo-count");

function updateCount() {
  const count = list.children.length;
  itemCount.textContent = `${count} ${count === 1 ? "item" : "items"}`;
  emptyMessage.hidden = count > 0;
}

form.addEventListener("submit", (event) => {
  event.preventDefault();

  const itemName = nameInput.value.trim();
  const itemDescription = descriptionInput.value.trim();
  if (!itemName || !itemDescription) {
    return;
  }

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

  const removeButton = document.createElement("button");
  removeButton.className = "todo-remove";
  removeButton.type = "button";
  removeButton.textContent = "Remove";
  removeButton.setAttribute("aria-label", `Remove ${itemName}`);
  removeButton.addEventListener("click", () => {
    item.remove();
    updateCount();
  });

  content.append(title, description);
  item.append(checkbox, content, removeButton);
  list.prepend(item);
  form.reset();
  nameInput.focus();
  updateCount();
});

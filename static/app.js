"use strict";

const byId = (id) => document.getElementById(id);
const statusText = (message) => { byId("status").textContent = message; };

async function api(path, body) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  const options = { signal: controller.signal };
  if (body !== undefined) {
    options.method = "POST";
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  try {
    const response = await fetch(path, options);
    const data = await response.json();
    if (!response.ok) {
      const error = new Error(data.error || "The request did not complete.");
      error.status = response.status;
      throw error;
    }
    return data;
  } finally {
    clearTimeout(timeout);
  }
}

function bubble(sender, text) {
  const item = document.createElement("li");
  const label = document.createElement("strong");
  item.className = sender === "You" || sender === "Customer" ? "message message--customer" : "message";
  item.dir = "auto";
  label.textContent = sender;
  item.append(label, document.createTextNode(text));
  return item;
}

function showThread(messages) {
  const labels = { customer: "Customer", staff: "Support" };
  byId("messages").replaceChildren(...messages.map((m) => bubble(labels[m.sender], m.text)));
}

function report(error) {
  statusText(error.status ? error.message : "The request did not complete. Try again.");
}

function busy(form, active) {
  form.setAttribute("aria-busy", String(active));
  form.querySelectorAll("button").forEach((button) => { button.disabled = active; });
}

function runCustomer() {
  const form = byId("chat-form");
  let ticket = sessionStorage.getItem("rj-ticket");
  let chat = sessionStorage.getItem("rj-chat");
  let reference = sessionStorage.getItem("rj-reference");
  let opening = null;
  let generation = 0;
  let pendingHandoff = null;
  let products = [];
  let sent = false;
  let updating = false;
  let previous = "";
  let closed = false;
  const profile = byId("profile");
  const topic = byId("topic");
  const safetyNotice = byId("safety-notice");
  const option = (value, label) => new Option(label, value);

  function showReference(value) {
    reference = value;
    if (value) sessionStorage.setItem("rj-reference", value);
    byId("chat-reference").textContent = value ? "Chat reference " + value : "";
    byId("copy-reference").hidden = !value;
  }

  byId("copy-reference").addEventListener("click", async () => {
    if (!reference) return;
    try {
      await navigator.clipboard.writeText(reference);
      statusText("Chat reference copied.");
    } catch {
      statusText("Chat reference: " + reference);
    }
  });

  function offerHandoff(request) {
    pendingHandoff = request;
    byId("handoff").hidden = !request;
  }

  async function ensureChat() {
    if (chat || ticket) return;
    if (!opening) {
      const current = generation;
      opening = api("/api/chat/start", {}).then((data) => {
        if (current !== generation) return;
        chat = data.chat;
        sessionStorage.setItem("rj-chat", chat);
        showReference(data.reference);
      }).finally(() => {
        if (current === generation) opening = null;
      });
    }
    await opening;
  }

  function showTopics() {
    topic.replaceChildren(option("", "General question"),
      ...products.map((product) => option(product.id, product.name)));
    byId("welcome").textContent = "How can I help you today?";
  }

  function showOrderChoices(rows, request, skipLabel) {
    const choices = byId("order-choices");
    choices.hidden = !rows.length;
    const buttons = rows.map((row) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = [row.reference, row.product, row.ordered_on, row.status]
        .filter(Boolean).join(" · ");
      button.addEventListener("click", () => send({ ...request, topic: row.reference }, false, true));
      return button;
    });
    if (buttons.length) {
      const skip = document.createElement("button");
      skip.type = "button";
      skip.className = "secondary";
      skip.textContent = skipLabel || "None of these orders";
      skip.addEventListener("click", () => send({ ...request, topic: "", no_order: true }, false, true));
      buttons.push(skip);
    }
    choices.replaceChildren(...buttons);
  }

  function showRecommendations(rows) {
    const buttons = rows.map((row) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = row.name + " · " + row.price;
      button.addEventListener("click", () => {
        topic.value = row.id;
        offerHandoff(null);
        byId("welcome").textContent = "What would you like to know about " + row.name + "?";
        byId("question").focus();
      });
      return button;
    });
    byId("recommendations").replaceChildren(...buttons);
  }

  profile.addEventListener("change", () => {
    offerHandoff(null);
    showOrderChoices([]);
    showTopics();
  });
  topic.addEventListener("change", () => {
    offerHandoff(null);
    showOrderChoices([]);
    if (topic.value) byId("welcome").textContent = "What would you like to know about this selection?";
  });
  byId("chat-context").addEventListener("submit", (event) => event.preventDefault());
  showReference(reference);
  ensureChat().catch(report);
  api("/api/product").then((data) => {
    byId("product").textContent = data.product;
    products = data.products;
    for (const user of data.profiles) profile.append(option(user.id, user.name));
    byId("demo-profile").hidden = !data.profiles.length;
    byId("demo-topic").hidden = !products.length;
    showTopics();
    const buttons = data.suggestions.map((question) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = question;
      button.addEventListener("click", () => {
        if (sent || ticket) return;
        byId("question").value = question;
        form.requestSubmit();
      });
      return button;
    });
    byId("suggestions").replaceChildren(...buttons);
    updateSuggestions();
  }).catch(report);

  function updateSuggestions() {
    byId("faq").hidden = Boolean(ticket) || !byId("suggestions").childElementCount;
    for (const button of byId("suggestions").children) button.disabled = sent;
    profile.disabled = topic.disabled = sent || Boolean(ticket);
    for (const button of byId("order-choices").children) button.disabled = sent;
  }

  function reset() {
    generation += 1;
    opening = null;
    sent = false;
    busy(form, false);
    ticket = null;
    chat = null;
    closed = false;
    previous = "";
    sessionStorage.removeItem("rj-ticket");
    sessionStorage.removeItem("rj-chat");
    sessionStorage.removeItem("rj-reference");
    showReference("");
    showRecommendations([]);
    showOrderChoices([]);
    ensureChat().catch(report);
    byId("messages").replaceChildren();
    offerHandoff(null);
    byId("new-chat").hidden = true;
    byId("handoff-message").hidden = true;
    byId("handoff-message").textContent = "";
    safetyNotice.textContent = "";
    updateSuggestions();
    statusText("");
  }

  async function refresh() {
    if (!ticket || updating) return;
    const current = ticket;
    updating = true;
    try {
      const data = await api("/api/conversation?id=" + encodeURIComponent(current));
      if (current !== ticket) return;
      const key = JSON.stringify(data);
      if (key === previous) return;
      previous = key;
      showReference(data.reference);
      showThread(data.messages);
      closed = Boolean(data.closed);
      offerHandoff(null);
      byId("new-chat").hidden = false;
      statusText(closed ? "Support closed this conversation."
        : data.assigned ? "Support is handling your conversation." : "Waiting for support.");
    } catch (error) {
      if (current === ticket) {
        if (error.status === 404 || error.status === 401) reset();
        report(error);
      }
    } finally {
      updating = false;
    }
  }

  byId("new-chat").addEventListener("click", reset);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const message = byId("question").value.trim();
    if (!message) return statusText("Enter a message first.");
    return send({ message, profile: profile.value, topic: topic.value });
  });
  byId("handoff").addEventListener("click", () => {
    if (pendingHandoff) return send(pendingHandoff, true);
  });

  async function send(request, handoff = false, orderSelection = false) {
    if (sent) return;
    if (closed) return statusText("Start a new chat to send another message.");
    const current = generation;
    const field = byId("question");
    const message = request.message;
    safetyNotice.textContent = "";
    sent = true;
    busy(form, true);
    statusText(handoff ? "Contacting support…" : "Checking your question…");
    updateSuggestions();
    try {
      if (ticket) {
        const result = await api("/api/reply", { ticket, message });
        if (current !== generation) return;
        if (result.answer) {
          safetyNotice.lang = result.reply_language;
          safetyNotice.textContent = result.answer;
          statusText("");
        } else {
          await refresh();
        }
      } else {
        await ensureChat();
        if (current !== generation) return;
        const data = await api("/api/chat", { ...request, chat, handoff });
        if (current !== generation) return;
        if (data.ticket) {
          ticket = data.ticket;
          offerHandoff(null);
          showReference(data.reference);
          showRecommendations([]);
          showOrderChoices([]);
          byId("handoff-message").textContent = data.answer;
          byId("handoff-message").hidden = false;
          updateSuggestions();
          sessionStorage.setItem("rj-ticket", ticket);
          await refresh();
        } else {
          const source = { nvidia: "NVIDIA", catalog: "Catalog", hosted: "Hosted model" }[data.reply_engine];
          const answer = bubble(source ? "Reply Bot · " + source : "Reply Bot", data.answer);
          if (data.reply_language || data.language) answer.lang = data.reply_language || data.language;
          if (!handoff && !orderSelection) byId("messages").append(bubble("You", message));
          byId("messages").append(answer);
          offerHandoff(data.handoff_available ? request : null);
          showOrderChoices(data.order_choices || [], request, data.order_skip);
          showRecommendations(data.recommendations || []);
          byId("messages").lastElementChild.scrollIntoView({ block: "nearest" });
          statusText("");
        }
      }
      byId("new-chat").hidden = false;
      if (current === generation && !handoff && field.value.trim() === message) field.value = "";
    } catch (error) {
      if (current !== generation) return;
      if (handoff && error.status === 409) offerHandoff(null);
      if (!ticket && error.status === 404) {
        chat = null;
        sessionStorage.removeItem("rj-chat");
        sessionStorage.removeItem("rj-reference");
        showReference("");
        offerHandoff(null);
        statusText("This chat expired. Send your message again to start a new one.");
      } else {
        report(error);
      }
    } finally {
      if (current === generation) {
        busy(form, false);
        sent = false;
        updateSuggestions();
      }
    }
  }
  refresh();
  setInterval(() => { if (!closed && !document.hidden) refresh(); }, 5000);
}

function runStaff() {
  const form = byId("login");
  const replyForm = byId("staff-reply");
  const buttons = ["claim", "release", "close"];
  let ticket = null;
  let acting = false;
  let offset = 0;
  let nextOffset = null;
  let revision = 0;

  function clearConversation() {
    ticket = null;
    byId("reply").value = "";
    byId("assignment").textContent = "Select an open conversation.";
    byId("customer-details").textContent = "";
    byId("messages").replaceChildren();
    buttons.forEach((action) => { byId(action).hidden = true; });
    replyForm.hidden = true;
  }

  function signedOut(message) {
    revision += 1;
    offset = 0;
    nextOffset = null;
    clearConversation();
    byId("tickets").replaceChildren();
    form.hidden = false;
    byId("inbox").hidden = true;
    statusText(message);
    byId("username").focus();
  }

  function staffError(error) {
    if (error.status === 401 && form.hidden) signedOut("Your session ended. Sign in again.");
    else report(error);
  }

  async function refresh() {
    const currentRevision = ++revision;
    const suffix = offset ? "?offset=" + offset : "";
    const data = await api("/api/staff/inbox" + suffix);
    if (currentRevision !== revision) return;
    nextOffset = data.next_offset ?? null;
    byId("inbox-prev").disabled = offset === 0;
    byId("inbox-next").disabled = nextOffset === null;
    form.hidden = true;
    byId("inbox").hidden = false;
    const items = data.tickets.map((row) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.className = "secondary";
      button.textContent = [row.reference, row.customer_name, row.order_reference, row.assignee || "Unassigned"]
        .filter(Boolean).join(" · ");
      button.addEventListener("click", () => {
        if (acting || ticket === row.id) return;
        clearConversation();
        ticket = row.id;
        refresh().catch(staffError);
      });
      item.append(button);
      return item;
    });
    byId("tickets").replaceChildren(...items);
    if (!items.length) byId("tickets").append(bubble("Inbox", "No open conversations."));
    if (ticket) {
      const current = ticket;
      let thread;
      try {
        thread = await api("/api/staff/conversation?id=" + encodeURIComponent(current));
      } catch (error) {
        if (currentRevision !== revision) return;
        if (error.status !== 404) throw error;
        clearConversation();
        return statusText("That conversation is no longer available to you.");
      }
      if (currentRevision !== revision || current !== ticket) return;
      byId("assignment").textContent = thread.closed ? "Closed" : (thread.assignee || "Unassigned");
      byId("customer-details").textContent = [thread.reference, thread.customer_name,
        thread.order_reference, thread.product, thread.order_status, "Language: " + thread.language_name]
        .filter(Boolean).join(" · ");
      showThread(thread.messages);
      const mine = !thread.closed && thread.assignee === data.staff;
      replyForm.hidden = !mine;
      byId("claim").hidden = Boolean(thread.closed || thread.assignee);
      byId("release").hidden = byId("close").hidden = !mine;
    }
    statusText("Signed in as " + data.staff + ".");
  }

  async function action(name, message) {
    if (acting || !ticket) return;
    acting = true;
    busy(replyForm, true);
    buttons.forEach((id) => { byId(id).disabled = true; });
    try {
      await api("/api/staff/action", { ticket, action: name, message });
      if (name === "reply") byId("reply").value = "";
      if (name === "close") clearConversation();
      await refresh();
    } catch (error) {
      if (error.status === 409) await refresh().catch(staffError);
      staffError(error);
    } finally {
      acting = false;
      busy(replyForm, false);
      buttons.forEach((id) => { byId(id).disabled = false; });
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const password = byId("password");
    busy(form, true);
    try {
      await api("/api/staff/login", { name: byId("username").value, password: password.value });
      await refresh();
    } catch (error) {
      staffError(error);
    } finally {
      password.value = "";
      busy(form, false);
    }
  });
  byId("logout").addEventListener("click", async () => {
    try {
      await api("/api/staff/logout", {});
      signedOut("Signed out.");
    } catch (error) { staffError(error); }
  });
  byId("refresh").addEventListener("click", () => refresh().catch(staffError));
  byId("inbox-prev").addEventListener("click", () => {
    if (acting || !offset) return;
    offset = Math.max(0, offset - 100);
    return refresh().catch(staffError);
  });
  byId("inbox-next").addEventListener("click", () => {
    if (acting || nextOffset === null) return;
    offset = nextOffset;
    return refresh().catch(staffError);
  });
  buttons.forEach((name) => byId(name).addEventListener("click", () => action(name)));
  replyForm.addEventListener("submit", (event) => {
    event.preventDefault();
    action("reply", byId("reply").value);
  });
  refresh().catch((error) => { if (error.status !== 401) report(error); });
}

if (byId("customer")) runCustomer();
if (byId("staff")) runStaff();

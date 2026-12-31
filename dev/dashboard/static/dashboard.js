(() => {
  "use strict";

  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const guildSelect = document.getElementById("guild-select");
  const pageTitles = {
    overview: ["Overview", "A clear view of your community and the things that need you."],
    members: ["Members", "Find people and manage roles without chasing IDs."],
    usercheckup: ["User checkup", "Review a member's recent presence, activity, timezone, and moderation signals."],
    analytics: ["Analytics", "Understand the activity BotKisser has recorded."],
    events: ["Event journal", "Search detailed Discord events and dashboard-managed actions."],
    databrowser: ["Data browser", "Browse all saved bot databases in read-only formatted view."],
    winter: ["Winter Signal", "See each member’s lantern progress in Hearthwild."],
    debrief: ["Debrief progress", "See how far each member has read the server and personal stories."],
    site: ["The Den Site", "Manage the Botkisser-integrated Den Site and Vercel deploys."],
    forms: ["Forms", "Manage verification/application form questions."],
    reactionroles: ["Reaction roles", "Manage reaction role bindings."],
    moderation: ["Moderation", "Review cases and keep the server safe."],
    rules: ["Rules & enforcement", "Define server rules and the actions staff should take."],
    tickets: ["Tickets", "Keep support conversations moving."],
    stickies: ["Sticky messages", "Manage messages that stay visible in active channels."],
    fireboard: ["Fireboard", "Review highlighted messages and contributor rankings."],
    leveling: ["Leveling", "Inspect and manage community XP and leaderboards."],
    commands: ["Commands & features", "Browse every command loaded by BotKisser."],
    hierarchy: ["Role hierarchy", "Rank the roles used for command access."],
    system: ["System actions", "Safe maintenance actions and feature status."],
    logs: ["Runtime logs", "Search recent output and troubleshoot the bot."],
    config: ["Bot settings", "Tune features, channels and roles."],
  };
  const state = {
    guilds: [],
    members: [],
    membersById: new Map(),
    assignableRoles: [],
    selectedMember: null,
    moderationCases: [],
    warnings: [],
    auditEntries: [],
    bans: [],
    tickets: [],
    ticketFilter: "open",
    closingTicket: null,
    logLines: [],
    configDraft: null,
    configRawMode: false,
    configResources: { roles: [], channels: [] },
    analyticsOffset: 0,
    analyticsRows: [],
    analyticsTotal: 0,
    levelingOffset: 0,
    levelingRows: [],
    levelingTotal: 0,
    fireboardEntries: [],
    stickies: [],
    commands: [],
    rules: { enabled: true, rules: [] },
    rulesDirty: false,
    events: [],
    userCheckupId: "",
    userCheckup: null,
    userCheckupMembers: [],
    winterMembers: [],
    debriefMembers: [],
    debriefPages: { available: false, members: [] },
    siteStatus: null,
    eventBefore: null,
    eventNextBefore: null,
    eventPrevious: [],
    dbName: "",
    dbTable: "",
    dbOffset: 0,
    dbTotal: 0,
    dbLimit: 100,
  };
  let toastTimer;
  let memberSearchTimer;
  let actionSearchTimer;
  let logRefreshTimer;
  let analyticsSearchTimer;
  let eventSearchTimer;
  let levelingSearchTimer;

  const requestCounts = {};
  // Returns a check for whether this is still the newest request of its kind
  function newestRequest(kind) {
    const mine = (requestCounts[kind] = (requestCounts[kind] || 0) + 1);
    return () => requestCounts[kind] === mine;
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[char]);
  }

  function showToast(message, isError = false) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.classList.toggle("error", isError);
    toast.classList.add("show");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove("show"), 3600);
  }

  function showPageError(message) {
    const error = document.getElementById("page-error");
    error.textContent = message;
    error.hidden = false;
  }

  function clearPageError() {
    const error = document.getElementById("page-error");
    error.textContent = "";
    error.hidden = true;
  }

  async function api(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      headers["X-CSRF-Token"] = csrf;
    }
    let response;
    try {
      response = await fetch(path, { ...options, headers, credentials: "same-origin" });
    } catch {
      throw new Error("Could not reach the dashboard server. Check that the bot is running.");
    }
    if (response.status === 401) {
      window.location.assign("/login");
      throw new Error("Your admin session ended. Sign in again.");
    }
    const isJson = response.headers.get("content-type")?.includes("application/json");
    const result = isJson
      ? await response.json()
      : { error: `Dashboard request failed (${response.status}).` };
    if (!response.ok) throw new Error(result.error || `Request failed (${response.status}).`);
    return result;
  }

  function currentGuild() {
    return guildSelect.value || "";
  }

  function guildQuery() {
    return `guild_id=${encodeURIComponent(currentGuild())}`;
  }

  function formatNumber(value) {
    const number = Number(value);
    return Number.isFinite(number) ? number.toLocaleString() : "—";
  }

  function formatDate(value, options = {}) {
    if (!value) return "Date unavailable";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return String(value);
    return new Intl.DateTimeFormat(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
      ...options,
    }).format(parsed);
  }

  function initials(name) {
    const parts = String(name || "?").trim().split(/\s+/).slice(0, 2);
    return parts.map((part) => part.slice(0, 1)).join("").toUpperCase() || "?";
  }

  function memberAvatar(member, className = "avatar") {
    const name = member.display_name || member.name || "Member";
    return member.avatar_url
      ? `<img class="${className} avatar-image" src="${escapeHtml(member.avatar_url)}" alt="${escapeHtml(name)}" loading="lazy" referrerpolicy="no-referrer">`
      : `<span class="${className} ${member.bot ? "bot" : ""}">${escapeHtml(initials(name))}</span>`;
  }

  function renderEmpty(message, className = "empty-state") {
    return `<div class="${className}">${escapeHtml(message)}</div>`;
  }

  function metricCards(items) {
    const tones = ["", "violet", "amber", "blue"];
    return items.map((item, index) => `
      <article class="metric-card">
        <div class="metric-topline">
          <span class="metric-label">${escapeHtml(item.label)}</span>
          <span class="metric-icon ${tones[index % tones.length]}">${escapeHtml(item.icon)}</span>
        </div>
        <strong class="metric-value">${escapeHtml(item.value)}</strong>
        <small class="metric-foot">${escapeHtml(item.foot)}</small>
      </article>
    `).join("");
  }

  function renderActivityChart(container, busyHours, full = false) {
    if (!Array.isArray(busyHours)) {
      container.innerHTML = renderEmpty("Activity data is unavailable.");
      return;
    }
    const counts = new Map(busyHours.map((row) => [Number(row.hour), Number(row.count)]));
    const max = Math.max(1, ...counts.values());
    container.innerHTML = Array.from({ length: 24 }, (_, hour) => {
      const count = counts.get(hour) || 0;
      const bucket = count === 0 ? 0 : Math.max(1, Math.ceil((count / max) * 10));
      const label = `${String(hour).padStart(2, "0")}:00 UTC`;
      return `
        <div class="${full ? "hour-column" : "activity-bar-wrap"}" title="${escapeHtml(label)} · ${formatNumber(count)} messages">
          <div class="${full ? `hour-bar h${bucket}` : `activity-bar bar-${bucket}`}"></div>
          ${full && hour % 3 === 0 ? `<span class="hour-label">${hour}</span>` : ""}
        </div>
      `;
    }).join("");
  }

  async function loadGuilds() {
    const guilds = await api("/api/guilds");
    state.guilds = guilds;
    const selected = currentGuild();
    guildSelect.replaceChildren();
    for (const guild of guilds) {
      const option = document.createElement("option");
      option.value = guild.id;
      option.textContent = guild.name;
      guildSelect.append(option);
    }
    if (!guilds.length) {
      const option = document.createElement("option");
      option.textContent = "No connected server";
      guildSelect.append(option);
      guildSelect.disabled = true;
      return;
    }
    guildSelect.disabled = false;
    guildSelect.value = guilds.some((guild) => guild.id === selected) ? selected : guilds[0].id;
    updateGuildBrand();
  }

  function updateGuildBrand() {
    const guild = state.guilds.find((item) => item.id === currentGuild());
    if (!guild) return;
    document.getElementById("sidebar-guild-name").textContent = guild.name;
    const image = document.getElementById("workspace-avatar-image");
    const fallback = document.getElementById("workspace-avatar-fallback");
    image.hidden = !guild.icon_url;
    fallback.hidden = Boolean(guild.icon_url);
    fallback.textContent = initials(guild.name);
    if (guild.icon_url) image.src = guild.icon_url;
  }

  function settledValue(result) {
    return result.status === "fulfilled" ? { data: result.value } : { error: result.reason.message };
  }

  async function loadOverview() {
    const [overviewResult, analyticsResult, ticketsResult, moderationResult] = await Promise.allSettled([
      api("/api/overview"),
      api(`/api/analytics?${guildQuery()}`),
      api(`/api/tickets?${guildQuery()}`),
      api(`/api/moderation?${guildQuery()}`),
    ]);
    const overview = settledValue(overviewResult);
    if (overview.error) throw new Error(overview.error);

    const analytics = settledValue(analyticsResult);
    const tickets = settledValue(ticketsResult);
    const moderation = settledValue(moderationResult);
    const guild = overview.data.guilds.find((item) => item.id === currentGuild()) || overview.data.guilds[0];
    const openTickets = tickets.data?.tickets.filter((ticket) => !ticket.closed_at) || [];
    const cases = moderation.data?.modlogs || [];
    const latency = overview.data.latency_ms == null ? "—" : `${overview.data.latency_ms} ms`;
    const messageTotal = analytics.data ? formatNumber(analytics.data.summary.messages) : "Unavailable";
    const memberTotal = guild ? formatNumber(guild.members) : "—";

    document.getElementById("overview-metrics").innerHTML = metricCards([
      { label: "Community members", value: memberTotal, foot: guild?.name || "Selected server", icon: "♙" },
      { label: "Messages tracked", value: messageTotal, foot: analytics.error ? analytics.error : "All recorded history", icon: "▥" },
      { label: "Open tickets", value: tickets.error ? "Unavailable" : formatNumber(openTickets.length), foot: tickets.error || "Waiting for a reply or resolution", icon: "▤" },
      { label: "Bot response", value: latency, foot: overview.data.ready ? `Online for ${formatDuration(overview.data.uptime_seconds)}` : "Bot is connecting", icon: "◉" },
    ]);
    document.getElementById("overview-greeting").textContent = `Good to see you, ${guild?.name || "admin"}.`;
    document.getElementById("overview-summary").textContent = overview.data.ready
      ? `${guild?.name || "Your server"} is connected. Here's what needs attention today.`
      : "BotKisser is starting up; some live controls may not be ready yet.";
    document.getElementById("overview-updated").textContent = `Updated ${new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" }).format(new Date())}`;
    const status = document.getElementById("bot-status");
    status.textContent = overview.data.ready ? "Bot online" : "Bot connecting";
    status.classList.toggle("offline", !overview.data.ready);
    document.getElementById("sidebar-status").textContent = overview.data.ready ? "BotKisser is online" : "Bot is connecting";
    document.getElementById("sidebar-latency").textContent = overview.data.latency_ms == null ? "Response time pending" : `${overview.data.latency_ms} ms response`;
    document.getElementById("sidebar-status-dot").classList.toggle("offline", !overview.data.ready);
    document.getElementById("workspace-dot")?.classList.toggle("offline", !overview.data.ready);
    document.getElementById("member-nav-count").textContent = guild ? formatNumber(guild.members) : "";
    document.getElementById("ticket-nav-count").textContent = tickets.data ? String(openTickets.length) : "";

    if (analytics.data) {
      renderActivityChart(document.getElementById("overview-activity-chart"), analytics.data.busy_hours);
    } else {
      document.getElementById("overview-activity-chart").innerHTML = renderEmpty(`Analytics unavailable: ${analytics.error}`);
    }

    const attention = document.getElementById("overview-attention");
    if (tickets.error) {
      attention.innerHTML = renderEmpty(`Ticket queue unavailable: ${tickets.error}`);
    } else if (!openTickets.length) {
      attention.innerHTML = `<div class="attention-empty"><span aria-hidden="true">✓</span><div><strong>All caught up</strong><small>No open tickets need attention right now.</small></div></div>`;
    } else {
      attention.innerHTML = `
        <div class="attention-summary"><strong class="attention-number">${openTickets.length}</strong><div class="attention-copy"><strong>Open conversations</strong><small>These tickets still have an active channel.</small></div></div>
        ${openTickets.slice(0, 2).map((ticket) => `
          <div class="attention-ticket"><span>#${escapeHtml(ticket.ticket_id)} · ${escapeHtml(ticket.owner_name || "Member")}</span><span>${formatDate(ticket.created_at)}</span></div>
        `).join("")}
      `;
    }

    const recent = document.getElementById("overview-recent-cases");
    recent.innerHTML = moderation.error
      ? renderEmpty(`Moderation history unavailable: ${moderation.error}`)
      : renderActivityRows(cases.slice(0, 4));
  }

  function formatDuration(seconds) {
    const total = Math.max(0, Number(seconds) || 0);
    const days = Math.floor(total / 86400);
    const hours = Math.floor((total % 86400) / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    if (days) return `${days}d ${hours}h`;
    if (hours) return `${hours}h ${minutes}m`;
    return `${minutes}m`;
  }

  function actionTone(action) {
    const name = String(action || "").toLowerCase();
    if (name.includes("warn")) return "warn";
    if (name.includes("ban")) return "ban";
    if (name.includes("kick")) return "kick";
    return "";
  }

  function actionSymbol(action) {
    const name = String(action || "").toLowerCase();
    if (name.includes("warn")) return "!";
    if (name.includes("ban")) return "⊘";
    if (name.includes("kick")) return "↗";
    if (name.includes("timeout")) return "◷";
    return "•";
  }

  function renderActivityRows(rows) {
    return rows.length ? rows.map((row) => `
      <div class="activity-row">
        <span class="activity-symbol ${actionTone(row.action)}">${actionSymbol(row.action)}</span>
        <span class="activity-detail"><strong>${escapeHtml(row.action || "Moderation action")} · ${escapeHtml(row.member_name || "Member not in cache")}</strong><small>${escapeHtml(row.reason || "No reason recorded")}</small></span>
        <span class="activity-time">${formatDate(row.timestamp, { year: undefined })}</span>
      </div>
    `).join("") : renderEmpty("No moderation activity recorded yet.");
  }

  function switchPage(page) {
    if (!pageTitles[page]) return;
    const activePage = document.querySelector(".page.active")?.id.replace("page-", "");
    if (activePage === "config" && page !== "config" && document.getElementById("config-state").classList.contains("dirty")) {
      if (!window.confirm("Leave settings without saving your changes?")) return;
    }
    if (activePage === "rules" && page !== "rules" && state.rulesDirty) {
      if (!window.confirm("Leave rules without saving your changes?")) return;
    }
    document.querySelectorAll(".page").forEach((section) => section.classList.toggle("active", section.id === `page-${page}`));
    document.querySelectorAll(".nav-link[data-page]").forEach((button) => button.classList.toggle("active", button.dataset.page === page));
    document.getElementById("page-title").textContent = pageTitles[page][0];
    document.getElementById("page-subtitle").textContent = pageTitles[page][1];
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop")?.classList.remove("open");
    clearPageError();
    loadPage(page);
    updateLogRefresh();
  }

  const loaders = {
    overview: loadOverview,
    members: () => loadMembers(document.getElementById("member-query").value),
    analytics: loadAnalytics,
    events: loadEvents,
    databrowser: loadDataBrowser,
    winter: loadWinterProgress,
    debrief: loadDebriefProgress,
    site: loadSite,
    forms: loadForms,
    reactionroles: loadReactionRoles,
    moderation: loadModeration,
    rules: loadRules,
    tickets: loadTickets,
    stickies: loadStickies,
    fireboard: loadFireboard,
    leveling: loadLeveling,
    commands: async () => { window.loadDiscordPermissions?.(); await loadCommands(); },
    hierarchy: async () => { await window.loadRoleHierarchy?.(); },
    usercheckup: loadUserCheckup,
    system: loadSystem,
    logs: loadLogs,
    config: loadConfig,
  };

  async function loadPage(page) {
    if (!loaders[page]) return;
    clearPageError();
    try {
      await loaders[page]();
    } catch (error) {
      showPageError(error.message || `Could not load ${pageTitles[page][0].toLowerCase()}.`);
    }
  }

  function pageIsActive(name) {
    return document.getElementById(`page-${name}`).classList.contains("active");
  }

  function rememberMembers(members) {
    state.members = members;
    for (const member of members) state.membersById.set(String(member.id), member);
  }

  async function loadMembers(query = "") {
    const isNewest = newestRequest("members");
    const response = await api(`/api/members?${guildQuery()}&q=${encodeURIComponent(query.trim())}`);
    if (!isNewest()) return;
    rememberMembers(response.members);
    state.assignableRoles = response.roles;
    const count = response.members.length;
    document.getElementById("member-count").textContent = query
      ? `${count} match${count === 1 ? "" : "es"}`
      : `${formatNumber(response.cached_member_count)} cached · showing ${formatNumber(count)}`;
    renderMemberCards();
    if (state.selectedMember && state.membersById.has(String(state.selectedMember.id))) {
      state.selectedMember = state.membersById.get(String(state.selectedMember.id));
      renderMemberDetail();
    }
  }

  function renderMemberCards() {
    const filter = document.getElementById("member-filter").value;
    const members = state.members.filter((member) => (
      filter === "all" || (filter === "bots" ? member.bot : !member.bot)
    ));
    const container = document.getElementById("members-grid");
    container.innerHTML = members.length ? members.map((member) => `
      <button class="member-card ${String(state.selectedMember?.id) === String(member.id) ? "selected" : ""}" type="button" data-open-member="${escapeHtml(member.id)}">
        ${memberAvatar(member)}
        <span class="member-card-copy"><strong>${escapeHtml(member.display_name)}${member.bot ? " · bot" : ""}</strong><small>@${escapeHtml(member.name)} · ${member.roles.length} role${member.roles.length === 1 ? "" : "s"}</small></span>
        <span class="member-card-arrow" aria-hidden="true">›</span>
      </button>
    `).join("") : renderEmpty("No matching members. Try a name or paste their Discord ID.");
  }

  function renderMemberDetail() {
    const member = state.selectedMember;
    const panel = document.getElementById("member-detail");
    if (!member) {
      panel.innerHTML = `<div class="detail-empty"><span class="detail-empty-icon">♙</span><h3>Pick a member</h3><p>Choose someone from the directory to view roles and actions.</p></div>`;
      return;
    }
    const currentRoleIds = new Set(member.roles.map((role) => String(role.id)));
    const availableRoles = state.assignableRoles.filter((role) => !currentRoleIds.has(String(role.id)));
    panel.innerHTML = `
      <div class="detail-header">
        ${memberAvatar(member)}
        <div class="detail-title"><h3>${escapeHtml(member.display_name)}</h3><p>@${escapeHtml(member.name)}${member.bot ? " · Bot" : ""}</p></div>
        <button class="copy-id" type="button" data-copy-id="${escapeHtml(member.id)}" title="Copy Discord ID">Copy ID</button>
      </div>
      <div class="detail-meta"><span>Joined</span><strong>${escapeHtml(member.joined_at ? formatDate(member.joined_at, { year: "numeric" }) : "Date unavailable")}</strong></div>
      <div class="detail-section-title"><span>Roles</span><span>${member.roles.length}</span></div>
      <div class="role-chip-list">
        ${member.roles.length ? member.roles.map((role) => `<span class="role-chip">${escapeHtml(role.name)}<button type="button" data-role-remove="${escapeHtml(role.id)}" aria-label="Remove ${escapeHtml(role.name)} role">×</button></span>`).join("") : `<span class="muted">No assigned roles</span>`}
      </div>
      <div class="role-add-row">
        <select id="role-add-select" aria-label="Choose a role to add">
          <option value="">Add a role…</option>
          ${availableRoles.map((role) => `<option value="${escapeHtml(role.id)}">${escapeHtml(role.name)}</option>`).join("")}
        </select>
        <button class="button secondary" type="button" id="role-add-button" ${availableRoles.length ? "" : "disabled"}>Add</button>
      </div>
      <div class="detail-section-title"><span>Member actions</span></div>
      <div class="detail-actions">
        <button class="button secondary" type="button" data-member-action="warn">Warn</button>
        <button class="button secondary" type="button" data-member-action="timeout">Timeout</button>
        <button class="button secondary" type="button" data-member-action="clear_timeout">Clear timeout</button>
        <button class="button secondary" type="button" data-member-action="kick">Kick</button>
        <button class="button danger" type="button" data-member-action="ban">Ban member</button>
      </div>
    `;
  }

  async function searchMembersForAction(query) {
    const results = document.getElementById("action-member-results");
    const action = document.getElementById("action-type").value;
    if (query.trim().length < 2) {
      results.innerHTML = query.trim() ? renderEmpty("Type at least two characters to search.") : "";
      return;
    }
    try {
      if (action === "unban") {
        await loadBans(false);
        const matches = state.bans.filter((user) => `${user.name} ${user.id} ${user.reason}`.toLowerCase().includes(query.toLowerCase()));
        renderActionMemberResults(matches.map((user) => ({ id: user.id, name: user.name, display_name: user.name, bot: false, banned: true })));
        return;
      }
      const response = await api(`/api/members?${guildQuery()}&q=${encodeURIComponent(query.trim())}`);
      for (const member of response.members) state.membersById.set(String(member.id), member);
      renderActionMemberResults(response.members);
    } catch (error) {
      results.innerHTML = renderEmpty(error.message);
    }
  }

  function renderActionMemberResults(members) {
    const results = document.getElementById("action-member-results");
    results.innerHTML = members.length ? members.slice(0, 8).map((member) => `
      <button type="button" class="member-search-result" data-action-member="${escapeHtml(member.id)}">
        ${memberAvatar(member)}
        <span><strong>${escapeHtml(member.display_name || member.name)}</strong><small>${member.bot ? "Bot account" : `@${escapeHtml(member.name)}`}</small></span>
      </button>
    `).join("") : renderEmpty("No matching members found.");
  }

  function setActionTarget(member) {
    state.actionTarget = member;
    const selected = document.getElementById("action-selected-member");
    const searchWrap = document.getElementById("action-member-search-wrap");
    selected.hidden = !member;
    searchWrap.hidden = Boolean(member);
    document.getElementById("action-member-results").innerHTML = "";
    if (member) {
      selected.innerHTML = `<strong>${escapeHtml(member.display_name || member.name || "Selected member")}</strong><button type="button" data-clear-action-member>Change</button>`;
    } else {
      selected.replaceChildren();
      document.getElementById("action-member-query").value = "";
    }
  }

  function updateActionDialogFields() {
    const action = document.getElementById("action-type").value;
    const labels = {
      warn: ["Record a warning", "Record warning"],
      timeout: ["Timeout member", "Apply timeout"],
      clear_timeout: ["Clear member timeout", "Clear timeout"],
      kick: ["Kick member", "Kick member"],
      ban: ["Ban member", "Ban member"],
      unban: ["Unban member", "Unban member"],
    };
    document.getElementById("action-dialog-title").textContent = labels[action][0];
    document.getElementById("action-submit").textContent = labels[action][1];
    document.getElementById("timeout-fields").hidden = action !== "timeout";
    const destructive = ["kick", "ban", "unban"].includes(action);
    document.getElementById("action-confirm-wrap").hidden = !destructive;
    document.getElementById("action-confirm").checked = false;
    document.getElementById("action-confirm-copy").textContent = action === "unban"
      ? "Confirm this user should be unbanned from the server."
      : `Confirm you want to ${action} this member.`;
    document.getElementById("action-submit").classList.toggle("danger", ["kick", "ban"].includes(action));
  }

  function openActionDialog(member = null, action = "warn") {
    const dialog = document.getElementById("action-dialog");
    document.getElementById("member-action-form").reset();
    document.getElementById("action-type").value = action;
    document.getElementById("action-reason").value = "";
    updateActionDialogFields();
    setActionTarget(member);
    dialog.showModal();
    if (!member) document.getElementById("action-member-query").focus();
    else document.getElementById("action-reason").focus();
  }

  async function submitMemberAction(event) {
    event.preventDefault();
    const action = document.getElementById("action-type").value;
    const member = state.actionTarget;
    const reason = document.getElementById("action-reason").value.trim();
    if (!member) {
      showToast("Choose a member first.", true);
      document.getElementById("action-member-query").focus();
      return;
    }
    if (!reason) {
      showToast("Add a reason so the action has context.", true);
      return;
    }
    if (["kick", "ban", "unban"].includes(action) && !document.getElementById("action-confirm").checked) {
      showToast("Confirm the action before continuing.", true);
      return;
    }
    const submit = document.getElementById("action-submit");
    submit.disabled = true;
    try {
      const payload = { guild_id: currentGuild(), user_id: String(member.id), reason };
      if (action === "warn") {
        await api("/api/moderation/warnings", { method: "POST", body: JSON.stringify(payload) });
      } else if (action === "unban") {
        payload.confirm_id = String(member.id);
        await api("/api/moderation/unban", { method: "POST", body: JSON.stringify(payload) });
      } else {
        payload.action = action;
        if (action === "timeout") payload.minutes = Number(document.getElementById("action-minutes").value);
        if (action === "kick" || action === "ban") payload.confirm_id = String(member.id);
        await api(`/api/members/${encodeURIComponent(member.id)}/action`, {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }
      document.getElementById("action-dialog").close();
      const displayName = member.display_name || member.name || "Member";
      showToast(`${action.replace("_", " ")} recorded for ${displayName}.`);
      const refreshResults = await Promise.allSettled([
        loadModeration(),
        pageIsActive("members") ? loadMembers(document.getElementById("member-query").value) : Promise.resolve(),
        pageIsActive("overview") ? loadOverview() : Promise.resolve(),
      ]);
      const refreshError = refreshResults.find((result) => result.status === "rejected");
      if (refreshError) showToast(`Action succeeded, but refresh failed: ${refreshError.reason.message}`, true);
    } catch (error) {
      showToast(error.message, true);
    } finally {
      submit.disabled = false;
    }
  }

  async function updateRole(member, roleId, action) {
    const button = document.getElementById(action === "add" ? "role-add-button" : "role-add-button");
    if (button) button.disabled = true;
    try {
      await api(`/api/members/${encodeURIComponent(member.id)}/roles`, {
        method: "POST",
        body: JSON.stringify({ guild_id: currentGuild(), role_id: roleId, action }),
      });
      const response = await api(`/api/members?${guildQuery()}&q=${encodeURIComponent(member.id)}`);
      const refreshed = response.members[0];
      if (refreshed) {
        state.membersById.set(String(refreshed.id), refreshed);
        state.selectedMember = refreshed;
      }
      showToast("Member roles updated.");
      await loadMembers(document.getElementById("member-query").value);
    } catch (error) {
      showToast(error.message, true);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function loadAnalytics() {
    const data = await api(`/api/analytics?${guildQuery()}`);
    document.getElementById("analytics-metrics").innerHTML = metricCards([
      { label: "Tracked members", value: formatNumber(data.summary.users), foot: "People with activity records", icon: "♙" },
      { label: "Messages recorded", value: formatNumber(data.summary.messages), foot: "All-time analytics total", icon: "▥" },
      { label: "Active channels", value: formatNumber(data.summary.channels), foot: "Channels with recorded messages", icon: "#" },
      { label: "Events retained", value: formatNumber(data.summary.events), foot: "Detailed journal records · indefinite", icon: "◷" },
    ]);
    renderRanking("top-users", data.top_users, (row) => row.member_name || "Member not in cache", (row) => `${formatNumber(row.message_count)} messages · last active ${row.last_active ? formatDate(row.last_active) : "unknown"}`, (row) => formatNumber(row.message_count));
    renderRanking("top-channels", data.top_channels, (row) => row.channel_name ? `#${row.channel_name}` : "Channel not in cache", (row) => `${formatNumber(row.messages)} messages`, (row) => formatNumber(row.messages));
    renderRanking("top-levels", data.levels, (row) => row.member_name || "Member not in cache", (row) => `Level ${formatNumber(row.level)} · ${formatNumber(row.xp)} XP`, (row) => `Lv ${formatNumber(row.level)}`);
    renderRanking("top-games", data.games, (row) => row.game, (row) => `${formatNumber(row.plays)} recorded status events`, (row) => formatNumber(row.plays));
    renderActivityChart(document.getElementById("hour-chart"), data.busy_hours, true);
    await loadAnalyticsDetails(state.analyticsOffset);
  }

  function renderDataTable(container, rows, columns, emptyMessage) {
    if (!rows.length) {
      container.innerHTML = renderEmpty(emptyMessage);
      return;
    }
    container.innerHTML = `
      <table class="data-table">
        <thead><tr>${columns.map((column) => `<th>${escapeHtml(column === "member_name" ? "Member" : column === "channel_name" ? "Channel" : column.endsWith("_id") ? `${humanize(column.replace(/_id$/, ""))} ID` : humanize(column))}</th>`).join("")}</tr></thead>
        <tbody>${rows.map((row) => `<tr>${columns.map((column) => {
          if (column === "member_name") {
            return `<td><span class="table-member">${memberAvatar({ display_name: row.member_name, avatar_url: row.avatar_url })}<span>${escapeHtml(row.member_name || "Member not in cache")}</span></span></td>`;
          }
          const value = column === "channel_name" ? row.channel_name ? `#${row.channel_name}` : "Channel not in cache"
            : row[column] == null ? "—" : row[column];
          return `<td>${escapeHtml(value)}</td>`;
        }).join("")}</tr>`).join("")}</tbody>
      </table>
    `;
  }

  async function loadAnalyticsDetails(offset = 0) {
    const isNewest = newestRequest("analytics");
    const dataset = document.getElementById("analytics-dataset").value;
    const query = document.getElementById("analytics-search").value.trim();
    const response = await api(`/api/analytics/details?${guildQuery()}&dataset=${encodeURIComponent(dataset)}&offset=${offset}&limit=100&q=${encodeURIComponent(query)}`);
    if (!isNewest()) return;
    state.analyticsOffset = response.offset;
    state.analyticsRows = response.rows;
    state.analyticsTotal = response.total;
    renderDataTable(document.getElementById("analytics-table"), response.rows, response.columns, "No records match this dataset and search.");
    const page = Math.floor(response.offset / response.limit) + 1;
    document.getElementById("analytics-row-count").textContent = `${formatNumber(response.total)} records`;
    document.getElementById("analytics-page-label").textContent = `Page ${page} · ${response.rows.length} rows`;
    document.getElementById("analytics-prev").disabled = response.offset === 0;
    document.getElementById("analytics-next").disabled = !response.has_more;
  }

  async function loadEvents() {
    const isNewest = newestRequest("events");
    const scope = document.getElementById("event-scope").value;
    const guildId = scope === "all" ? "all" : currentGuild();
    const eventType = document.getElementById("event-type").value;
    const query = document.getElementById("event-search").value.trim();
    const before = state.eventBefore ? `&before=${encodeURIComponent(state.eventBefore)}` : "";
    const response = await api(`/api/events?guild_id=${encodeURIComponent(guildId)}&type=${encodeURIComponent(eventType)}&q=${encodeURIComponent(query)}&limit=50${before}`);
    if (!isNewest()) return;
    state.events = response.events;
    state.eventNextBefore = response.next_before;
    const typeSelect = document.getElementById("event-type");
    const selectedType = typeSelect.value;
    typeSelect.innerHTML = `<option value="">All event types</option>${response.types.map((item) => `<option value="${escapeHtml(item.event_type)}">${escapeHtml(item.event_type)} · ${formatNumber(item.count)}</option>`).join("")}`;
    if (response.types.some((item) => item.event_type === selectedType)) typeSelect.value = selectedType;
    renderEvents();
    const total = response.types.reduce((sum, item) => sum + Number(item.count), 0);
    document.getElementById("event-count").textContent = `${formatNumber(total)} matching event records · newest first`;
    document.getElementById("event-page-label").textContent = state.eventBefore ? `Older events · ${response.events.length} shown` : `${response.events.length} latest events`;
    document.getElementById("event-prev").disabled = !state.eventPrevious.length;
    document.getElementById("event-next").disabled = !response.has_more;
  }

  function renderEvents() {
    const container = document.getElementById("event-list");
    container.innerHTML = state.events.length ? state.events.map((row) => {
      const eventLabel = humanize(row.event_type);
      const who = row.actor_name || row.target_name || (row.actor_id ? `User ${row.actor_id}` : "Discord event");
      const channel = row.channel_name ? `#${row.channel_name}` : row.channel_id ? `Channel ${row.channel_id}` : "No channel";
      const payload = JSON.stringify(row.payload, null, 2);
      return `
        <article class="event-card">
          <div class="event-card-heading">
            <span class="event-kind">${escapeHtml(eventLabel)}</span>
            <time datetime="${escapeHtml(row.occurred_at)}">${escapeHtml(formatDate(row.occurred_at, { year: "numeric" }))}</time>
          </div>
          <div class="event-summary">
            <span><strong>${escapeHtml(who)}</strong>${row.target_name && row.actor_name ? ` → ${escapeHtml(row.target_name)}` : ""}</span>
            <span>${escapeHtml(channel)}${row.guild_id ? ` · Server ${escapeHtml(row.guild_id)}` : " · Direct message / global"}</span>
          </div>
          <details class="event-payload"><summary>Full event payload</summary><pre>${escapeHtml(payload)}</pre></details>
          <small class="event-record-id">Event #${escapeHtml(row.event_id)}</small>
        </article>
      `;
    }).join("") : renderEmpty("No events match this server, event type and search.");
  }

  async function loadUserCheckup() {
    // load members list for picker (reuse members API)
    try {
      const q = (document.getElementById("usercheckup-query")?.value || "").trim();
      const data = await api(`/api/members?${guildQuery()}&q=${encodeURIComponent(q)}`);
      const members = Array.isArray(data) ? data : (Array.isArray(data?.members) ? data.members : (Array.isArray(data?.items) ? data.items : []));
      state.userCheckupMembers = members;
      renderUserCheckupMembers();
    } catch (e) {
      document.getElementById("usercheckup-member-list").innerHTML = renderEmpty("Could not load members: " + escapeHtml(e.message || String(e)));
    }
    // if an id is selected, refresh details
    const id = (document.getElementById("usercheckup-id")?.value || state.userCheckupId || "").trim();
    if (id) {
      await loadUserCheckupDetails(id);
    } else {
      renderUserCheckup();
    }
  }

  function renderUserCheckupMembers() {
    const rows = (Array.isArray(state.userCheckupMembers) ? state.userCheckupMembers : []).slice(0, 100);
    const el = document.getElementById("usercheckup-member-list");
    if (!rows.length) { el.innerHTML = renderEmpty("No members match."); return; }
    el.innerHTML = rows.map((m) => {
      const name = m.display_name || m.username || m.name || "Unknown";
      const id = String(m.user_id || m.id || "");
      return `<button class="uc-chip" type="button" data-usercheckup-pick="${escapeHtml(id)}" aria-pressed="${id === state.userCheckupId}">
        ${memberAvatar({ display_name: name, avatar_url: m.avatar_url })}<span><strong>${escapeHtml(name)}</strong><small>${escapeHtml(m.username || m.name || id)}</small></span></button>`;
    }).join("");
  }

  async function loadUserCheckupDetails(userId) {
    state.userCheckupId = String(userId || "").trim();
    const isNewest = newestRequest("checkup");
    const box = document.getElementById("usercheckup-result");
    box.innerHTML = `<section class="panel"><p class="muted">Loading checkup for ${escapeHtml(state.userCheckupId)}…</p></section>`;
    try {
      const data = await api(`/api/user-checkup?${guildQuery()}&user_id=${encodeURIComponent(state.userCheckupId)}`);
      if (!isNewest()) return;
      state.userCheckup = data;
      renderUserCheckup();
    } catch (e) {
      if (!isNewest()) return;
      state.userCheckup = { error: e.message || String(e) };
      renderUserCheckup();
    }
  }

  function renderUserCheckup() {
    const data = state.userCheckup;
    const box = document.getElementById("usercheckup-result");
    const statusEl = document.getElementById("usercheckup-status");
    const eventsEl = document.getElementById("usercheckup-events");
    const modEl = document.getElementById("usercheckup-mod");
    if (!data) {
      box.innerHTML = `<section class="panel"><p class="muted">Select a member to run a checkup.</p></section>`;
      statusEl.innerHTML = ""; eventsEl.innerHTML = ""; modEl.innerHTML = "";
      return;
    }
    if (data.error) {
      box.innerHTML = `<section class="panel"><p class="form-feedback" data-state="error">${escapeHtml(data.error)}</p></section>`;
      statusEl.innerHTML = ""; eventsEl.innerHTML = ""; modEl.innerHTML = "";
      return;
    }
    const p = data.profile || {};
    const a = data.analytics || {};
    const u = a.user || {};
    const lvl = data.leveling;
    const tz = (data.debrief || {}).timezone;
    const channels = a.top_channels || [];
    const most = Math.max(1, ...channels.map((c) => Number(c.message_count ?? c.messages ?? c.count) || 0));
    const channelRows = channels.map((c) => {
      const n = Number(c.message_count ?? c.messages ?? c.count) || 0;
      return `<li><span>${escapeHtml(c.channel_name || String(c.channel_id || ""))}</span><strong>${formatNumber(n)}</strong><progress max="${most}" value="${n}"></progress></li>`;
    }).join("");
    const pills = (items) => items.map((t) => `<span class="pill">${escapeHtml(t)}</span>`).join(" ");
    const roles = pills((p.roles || []).map((r) => r.name)) || '<span class="muted">No roles / not in server</span>';
    const games = pills((a.games || []).map((g) => `${g.game} (${formatNumber(g.plays || 0)})`)) || '<span class="muted">No game data</span>';
    const acts = (p.activities || []).map((x) => escapeHtml([x.type, x.name, x.details, x.state].filter(Boolean).join(" · "))).join("<br>") || "None visible";
    const notes = (data.notes || []).map((n) => `<p class="uc-note">⚠ ${escapeHtml(n)}</p>`).join("");
    const debrief = data.debrief || {};
    const dp = debrief.progress || {};
    const date = (v, none) => (v ? formatDate(v, { year: "numeric" }) : none);
    const tile = (label, value, foot) => `<div class="uc-tile"><small>${escapeHtml(label)}</small><strong>${escapeHtml(value)}</strong><span>${escapeHtml(foot || "")}</span></div>`;
    const bar = (label, v) => `<li><span>${label}</span><strong>${v ? `${formatNumber(v.slide)} / ${formatNumber(v.total)}` : "No data"}</strong><progress max="100" value="${v ? Number(v.progress_percent) || 0 : 0}"></progress></li>`;
    const name = p.display_name || p.name || String(p.user_id || "Unknown");
    const status = String(p.status || "unknown").toLowerCase();
    const warnCount = ((data.moderation || {}).warnings || []).length;
    const nFinal = debrief.n_final_message_access;

    box.innerHTML = `
      <section class="panel uc-hero">
        ${memberAvatar({ display_name: name, avatar_url: p.avatar_url })}
        <div>
          <h3>${escapeHtml(name)} <span class="uc-status" data-status="${escapeHtml(status)}">${escapeHtml(status)}</span></h3>
          <p class="muted">@${escapeHtml(p.name || "")} · <code>${escapeHtml(String(p.user_id || ""))}</code>${p.bot ? " · BOT" : ""}${p.in_guild === false ? " · Not in this server" : ""}</p>
          <div>${roles}</div>
        </div>
      </section>
      ${notes}
      <div class="uc-tiles">
        ${tile("Last online", date(a.last_online_seen, "No record"), "From status history")}
        ${tile("Last message", date(u.last_active, "No record"), "From analytics")}
        ${tile("Messages", formatNumber(u.message_count || 0), "Counted by analytics")}
        ${tile("Level", lvl ? formatNumber(lvl.level) : "None", lvl ? `${formatNumber(lvl.xp)} XP` : "No leveling row")}
        ${tile("Timezone", tz || "Unknown", debrief.timezone_source)}
        ${tile("Warnings", formatNumber(warnCount), "See Moderation tab")}
      </div>
      <div class="uc-columns">
        <section class="panel"><h3>Where they talk</h3><ul class="uc-bars">${channelRows || '<li class="muted">No channel data</li>'}</ul></section>
        <section class="panel"><h3>Den Debrief</h3><ul class="uc-bars">${bar("Server story", dp.server)}${bar("Personal story", dp.personal)}${bar("Combined", dp.combined)}</ul>
          <p class="muted">N’s final message: ${nFinal === true ? "Yes" : nFinal === false ? "No" : "Unknown"}</p></section>
        <section class="panel"><h3>About</h3><dl class="uc-about">
          <dt>Activity now</dt><dd>${acts}</dd>
          <dt>Account created</dt><dd>${escapeHtml(date(p.created_at, "Unknown"))}</dd>
          <dt>Joined server</dt><dd>${escapeHtml(date(p.joined_at, "Unknown"))}</dd>
          <dt>Games</dt><dd>${games}</dd></dl></section>
      </div>`;

    const statusRows = (a.status_changes || []).slice(0, 100);
    statusEl.innerHTML = statusRows.length ? `<table class="data-table"><thead><tr><th>Time</th><th>From</th><th>To</th></tr></thead><tbody>${
      statusRows.map((s) => `<tr><td>${escapeHtml(formatDate(s.timestamp,{year:'numeric'}))}</td><td>${escapeHtml(s.from_status||"")}</td><td>${escapeHtml(s.to_status||"")}</td></tr>`).join("")
    }</tbody></table>` : renderEmpty("No status change records.");

    const evRows = (a.recent_events || []).slice(0, 100);
    eventsEl.innerHTML = evRows.length ? `<table class="data-table"><thead><tr><th>Time</th><th>Event</th><th>Channel</th><th>Actor</th><th>Target</th><th>Payload</th></tr></thead><tbody>${
      evRows.map((e) => `<tr>
        <td>${escapeHtml(formatDate(e.occurred_at,{year:'numeric'}))}</td>
        <td><code>${escapeHtml(e.event_type||"")}</code></td>
        <td>${escapeHtml(e.channel_name || e.channel_id || "")}</td>
        <td><code>${escapeHtml(String(e.actor_id||""))}</code></td>
        <td><code>${escapeHtml(String(e.target_id||""))}</code></td>
        <td><details><summary>payload</summary><pre style="white-space:pre-wrap;max-width:520px;">${escapeHtml(String(e.payload_json||""))}</pre></details></td>
      </tr>`).join("")
    }</tbody></table>` : renderEmpty("No matching event log entries.");

    const warns = ((data.moderation||{}).warnings || []);
    const mlogs = ((data.moderation||{}).modlogs || []);
    modEl.innerHTML = `
      <div class="metric-card" style="margin-bottom:10px;"><p class="eyebrow">WARNINGS</p><h3>${formatNumber(warns.length)}</h3><p class="muted">Showing up to 50 most recent</p></div>
      ${warns.length ? `<div class="data-table-wrap"><table class="data-table"><thead><tr><th>Warning</th></tr></thead><tbody>${warns.map((w)=>`<tr><td><pre style="white-space:pre-wrap;">${escapeHtml(JSON.stringify(w,null,2))}</pre></td></tr>`).join("")}</tbody></table></div>` : renderEmpty("No warnings found.")}
      <div class="metric-card" style="margin:10px 0;"><p class="eyebrow">MOD LOGS</p><h3>${formatNumber(mlogs.length)}</h3></div>
      ${mlogs.length ? `<div class="data-table-wrap"><table class="data-table"><thead><tr><th>Mod log</th></tr></thead><tbody>${mlogs.map((w)=>`<tr><td><pre style="white-space:pre-wrap;">${escapeHtml(JSON.stringify(w,null,2))}</pre></td></tr>`).join("")}</tbody></table></div>` : ""}
    `;
  }

  async function loadCommands() {
    const response = await api("/api/commands");
    state.commands = response;
    renderCommands();
  }

  function renderCommands() {
    const query = document.getElementById("command-search").value.trim().toLowerCase();
    const commands = state.commands.filter((command) => (
      !query || `${command.name} ${command.description} ${command.subsystem} ${command.kind}`.toLowerCase().includes(query)
    ));
    document.getElementById("command-count").textContent = `${formatNumber(state.commands.length)} loaded commands · ${formatNumber(commands.length)} shown`;
    const groups = new Map();
    for (const command of commands) {
      if (!groups.has(command.subsystem)) groups.set(command.subsystem, []);
      groups.get(command.subsystem).push(command);
    }
    document.getElementById("command-list").innerHTML = groups.size ? Array.from(groups, ([subsystem, items]) => `
      <details class="command-group" open>
        <summary><strong>${escapeHtml(humanize(subsystem.replace(/Cog$/, "")))}</strong><span>${items.length} commands</span></summary>
        <div class="command-group-items">${items.map((command) => `
          <article class="command-item">
            <span class="command-name">/${escapeHtml(command.name)}</span>
            <span class="command-kind">${escapeHtml(command.kind)}</span>
            <p>${escapeHtml(command.description)}</p>
          </article>
        `).join("")}</div>
      </details>
    `).join("") : renderEmpty("No loaded commands match this search.");
  }

  function resetEventCursor() {
    state.eventBefore = null;
    state.eventNextBefore = null;
    state.eventPrevious = [];
  }

  async function loadLeveling(offset = state.levelingOffset) {
    const isNewest = newestRequest("leveling");
    const query = document.getElementById("leveling-search").value.trim();
    const response = await api(`/api/analytics/details?${guildQuery()}&dataset=leveling&offset=${offset}&limit=100&q=${encodeURIComponent(query)}`);
    if (!isNewest()) return;
    state.levelingRows = response.rows;
    state.levelingTotal = response.total;
    state.levelingOffset = response.offset;
    document.getElementById("leveling-metrics").innerHTML = metricCards([
      { label: "Members with XP", value: formatNumber(response.total), foot: "All recorded leveling profiles", icon: "♙" },
      { label: "Page size", value: formatNumber(response.rows.length), foot: "Members in this page", icon: "▤" },
      { label: "Leaderboard", value: "Live", foot: "Sorted by level, then XP", icon: "↑" },
      { label: "XP curve", value: "75 + 100 × (level − 1)", foot: "XP required for each next level", icon: "✦" },
    ]);
    document.getElementById("leveling-table").innerHTML = response.rows.length ? `
      <table class="data-table">
        <thead><tr><th>Rank</th><th>Member</th><th>Discord ID</th><th>Level</th><th>XP in level</th><th>Progress</th><th>Manage</th></tr></thead>
        <tbody>${response.rows.map((row, index) => {
          const needed = 75 + 100 * (Number(row.level) - 1);
          const progress = needed ? Math.min(100, Math.round((Number(row.xp) / needed) * 100)) : 0;
          return `<tr>
            <td>#${formatNumber(response.offset + index + 1)}</td>
            <td><span class="table-member">${memberAvatar({ display_name: row.member_name, avatar_url: row.avatar_url })}<span>${escapeHtml(row.member_name || "Member not in cache")}</span></span></td>
            <td class="table-id">${escapeHtml(row.user_id)}</td>
            <td>${formatNumber(row.level)}</td>
            <td>${formatNumber(row.xp)} / ${formatNumber(needed)}</td>
            <td><span class="level-progress"><span style="width:${progress}%"></span></span>${progress}%</td>
            <td><button class="button secondary table-action" type="button" data-edit-level="${escapeHtml(row.user_id)}" data-member-name="${escapeHtml(row.member_name || "Member")}">Manage</button></td>
          </tr>`;
        }).join("")}</tbody>
      </table>
    ` : renderEmpty("No leveling profiles match this search.");
    const page = Math.floor(response.offset / response.limit) + 1;
    document.getElementById("leveling-page-label").textContent = `Page ${page} · ${response.rows.length} rows`;
    document.getElementById("leveling-prev").disabled = response.offset === 0;
    document.getElementById("leveling-next").disabled = !response.has_more;
  }

  async function loadWinterProgress() {
    const response = await api(`/api/winter/progress?${guildQuery()}`);
    state.winterMembers = response.members;
    document.getElementById("winter-progress-metrics").innerHTML = metricCards([
      { label: "Participants", value: formatNumber(response.participants), foot: "Opened the Winter Signal activity", icon: "♙" },
      { label: "Completed", value: formatNumber(response.completed), foot: `All ${response.puzzle_count} lanterns lit`, icon: "✦" },
      { label: "Average progress", value: `${response.average_lit} / ${response.puzzle_count}`, foot: "Lanterns lit per participant", icon: "🏮" },
    ]);
    renderWinterProgress();
  }

  function renderWinterProgress() {
    const query = document.getElementById("winter-progress-search").value.trim().toLowerCase();
    const members = state.winterMembers.filter((member) => (
      !query || `${member.member_name} ${member.user_id}`.toLowerCase().includes(query)
    ));
    document.getElementById("winter-progress-count").textContent =
      `${formatNumber(members.length)} of ${formatNumber(state.winterMembers.length)} participants`;
    const container = document.getElementById("winter-progress-table");
    container.innerHTML = members.length ? `
      <table class="data-table">
        <thead><tr><th>Member</th><th>Lanterns lit</th><th>Progress</th><th>Status</th><th>Lantern numbers</th></tr></thead>
        <tbody>${members.map((member) => `
          <tr>
            <td><span class="table-member">${memberAvatar({ display_name: member.member_name, avatar_url: member.avatar_url })}<span>${escapeHtml(member.member_name)}</span></span></td>
            <td>${formatNumber(member.lit_count)} / 12</td>
            <td><span class="level-progress"><span style="width:${member.progress_percent}%"></span></span>${member.progress_percent}%</td>
            <td>${member.completed ? "Completed" : member.met ? "In progress" : "Started"}</td>
            <td>${member.lit.length ? member.lit.map((number) => `#${number}`).join(", ") : "None yet"}</td>
          </tr>
        `).join("")}</tbody>
      </table>
    ` : renderEmpty("No Winter Signal participants match this search.");
  }

  async function loadDataBrowser() {
    const dbSel = document.getElementById("db-select");
    const tableSel = document.getElementById("db-table-select");
    const meta = document.getElementById("db-meta");
    try {
      const data = await api("/api/data/databases");
      const dbs = data.databases || [];
      dbSel.innerHTML = dbs.map(d => `<option value="${escapeHtml(d.name)}">${escapeHtml(d.name)}</option>`).join("") || '<option value="">No databases</option>';
      if (state.dbName && dbs.some(d=>d.name===state.dbName)) dbSel.value = state.dbName;
      await loadDbTables();
    } catch (e) { meta.textContent = e.message; }
  }

  async function loadDbTables() {
    const dbSel = document.getElementById("db-select");
    const tableSel = document.getElementById("db-table-select");
    const meta = document.getElementById("db-meta");
    state.dbName = dbSel.value;
    state.dbTable = "";
    state.dbOffset = 0;
    tableSel.innerHTML = '<option value="">Select table…</option>';
    if (!state.dbName) return;
    try {
      const data = await api(`/api/data/tables?db=${encodeURIComponent(state.dbName)}`);
      const tables = data.tables || [];
      tableSel.innerHTML = tables.map(t => `<option value="${escapeHtml(t.name)}">${escapeHtml(t.name)} (${t.row_count ?? "?"} rows)</option>`).join("") || '<option value="">No tables</option>';
      meta.textContent = `${tables.length} tables/views in ${state.dbName}`;
    } catch (e) { meta.textContent = e.message; }
  }

  async function loadDbRows() {
    const dbSel = document.getElementById("db-select");
    const tableSel = document.getElementById("db-table-select");
    const wrap = document.getElementById("db-table-wrap");
    const meta = document.getElementById("db-meta");
    const label = document.getElementById("db-page-label");
    state.dbName = dbSel.value;
    state.dbTable = tableSel.value;
    if (!state.dbName || !state.dbTable) { wrap.innerHTML = renderEmpty("Select a database and table."); return; }
    wrap.innerHTML = renderEmpty("Loading…");
    try {
      const data = await api(`/api/data/rows?db=${encodeURIComponent(state.dbName)}&table=${encodeURIComponent(state.dbTable)}&limit=${state.dbLimit}&offset=${state.dbOffset}`);
      state.dbTotal = data.total || 0;
      const cols = data.columns || [];
      const rows = data.rows || [];
      meta.textContent = `${state.dbName} / ${state.dbTable} — ${state.dbTotal} rows total`;
      const end = Math.min(state.dbOffset + rows.length, state.dbTotal);
      label.textContent = state.dbTotal ? `${state.dbOffset + 1}-${end} of ${state.dbTotal}` : "0 rows";
      if (!rows.length) { wrap.innerHTML = renderEmpty("No rows."); return; }
      wrap.innerHTML = `<table class="data-table"><thead><tr>${cols.map(c=>`<th>${escapeHtml(c)}</th>`).join("")}</tr></thead><tbody>
        ${rows.map(r=>`<tr>${cols.map(c=>`<td title="${escapeHtml(String(r[c] ?? ""))}">${escapeHtml(typeof r[c] === "object" ? JSON.stringify(r[c]) : String(r[c] ?? ""))}</td>`).join("")}</tr>`).join("")}
      </tbody></table>`;
    } catch (e) { wrap.innerHTML = renderEmpty(e.message); meta.textContent = e.message; }
  }

  async function loadSystem() {
    const box = document.getElementById("system-features");
    box.innerHTML = renderEmpty("Loading…");
    try {
      const data = await api("/api/features");
      const cogs = (data.cogs||[]).map(c=>`<li>${escapeHtml(c)}</li>`).join("");
      const games = (data.arcade_games||[]).map(g=>`<li>${escapeHtml(g)}</li>`).join("") || "<li class=\"muted\">None found</li>";
      box.innerHTML = `
        <div class="panel" style="margin:0">
          <p><strong>Loaded cogs</strong></p><ul>${cogs || "<li>None</li>"}</ul>
          <p><strong>Arcade games</strong></p><ul>${games}</ul>
          <p><strong>Artfight linked users:</strong> ${escapeHtml(String(data.artfight?.linked_users ?? "unknown"))}</p>
          <p><strong>Intro configured:</strong> ${escapeHtml(String(data.intro?.configured ?? false))}</p>
          <p><strong>Debrief cog loaded:</strong> ${escapeHtml(String(data.debrief?.cog_loaded ?? false))}</p>
          <p class="muted">Intro/DM/command/ticket/logging settings are editable in Bot settings (config). Use /debrief-admin render for debrief runs and the Debrief page for progress/preview.</p>
        </div>`;
    } catch (e) {
      box.innerHTML = renderEmpty(e.message);
    }
  }

  async function loadReactionRoles() {
    const count = document.getElementById("reactionroles-count");
    const table = document.getElementById("reactionroles-table");
    count.textContent = "Loading…";
    try {
      const data = await api("/api/reaction-roles");
      const rows = data.bindings || [];
      count.textContent = `${rows.length} binding${rows.length === 1 ? "" : "s"}`;
      if (!rows.length) { table.innerHTML = renderEmpty("No reaction role bindings found."); return; }
      table.innerHTML = `<table class="data-table"><thead><tr><th>Emoji</th><th>Role ID</th><th>Channel</th><th>Message</th><th></th></tr></thead><tbody>
        ${rows.map(r => `<tr>
          <td>${escapeHtml(r.emoji || r.emoji_key)}</td>
          <td><code>${escapeHtml(r.role_id)}</code></td>
          <td><code>${escapeHtml(r.channel_id)}</code></td>
          <td><code>${escapeHtml(r.message_id)}</code></td>
          <td><button class="button secondary rr-delete" data-message-id="${escapeHtml(r.message_id)}" data-emoji="${escapeHtml(r.emoji || r.emoji_key)}">Remove</button></td>
        </tr>`).join("")}
      </tbody></table>`;
      table.querySelectorAll(".rr-delete").forEach(btn => btn.addEventListener("click", async () => {
        if (!window.confirm("Remove this reaction role?")) return;
        btn.disabled = true;
        try {
          await api("/api/reaction-roles/delete", { method: "POST", body: JSON.stringify({ message_id: btn.dataset.messageId, emoji: btn.dataset.emoji }) });
          showToast("Reaction role removed.");
          loadReactionRoles();
        } catch (e) { showToast(e.message, true); btn.disabled = false; }
      }));
    } catch (e) {
      count.textContent = "";
      table.innerHTML = renderEmpty(e.message);
    }
  }

  async function loadDebriefProgress() {
    const response = await api(`/api/debrief/progress?${guildQuery()}`);
    state.debriefMembers = response.members;
    document.getElementById("debrief-progress-metrics").innerHTML = metricCards([
      { label: "Participants", value: formatNumber(response.participants), foot: `Opened the ${response.year} debrief`, icon: "♙" },
      { label: "Stories finished", value: `${formatNumber(response.completed)} / ${formatNumber(response.participants)}`, foot: "Reached the last slide", icon: "✦" },
      { label: "Full stories finished", value: `${formatNumber(response.full_completed)} / ${formatNumber(response.full_participants)}`, foot: "Personal and Den slides in one story", icon: "▤" },
    ]);
    renderDebriefProgress();
    try {
      state.debriefPages = await api(`/api/debrief/pages?${guildQuery()}`);
    } catch (error) {
      state.debriefPages = { available: false, members: [] };
    }
    renderDebriefPreview();
  }

  function renderDebriefPreview() {
    const pages = state.debriefPages;
    const container = document.getElementById("debrief-preview-table");
    const count = document.getElementById("debrief-preview-count");
    if (!pages.available) {
      count.textContent = "";
      container.innerHTML = renderEmpty("No synced debrief found. Set DEBRIEF_DIR in the bot's .env to the folder the Mac syncs into.");
      return;
    }
    const query = document.getElementById("debrief-preview-search").value.trim().toLowerCase();
    const members = pages.members.filter((member) => (
      !query || `${member.member_name} ${member.user_id}`.toLowerCase().includes(query)
    ));
    count.textContent = `${formatNumber(members.length)} of ${formatNumber(pages.members.length)} personal pages`;
    const link = (id, label, plain = false) =>
      `<a class="button secondary" target="_blank" rel="noopener" href="/debrief-preview/open/${encodeURIComponent(id)}${plain ? "?plain=1" : ""}">${label}</a>`;
    container.innerHTML = `
      <table class="data-table">
        <thead><tr><th>Member</th><th>Open</th></tr></thead>
        <tbody>
          <tr><td><span class="table-member"><span>Server story only</span></span></td><td>${link("server", "Server page")}</td></tr>
          ${members.map((member) => `
          <tr>
            <td><span class="table-member">${memberAvatar({ display_name: member.member_name, avatar_url: member.avatar_url })}<span>${escapeHtml(member.member_name)}</span></span></td>
            <td>${link(member.user_id, "As in Discord")} ${link(member.user_id, "Plain page", true)}</td>
          </tr>`).join("")}
        </tbody>
      </table>`;
  }

  function renderDebriefProgress() {
    const query = document.getElementById("debrief-progress-search").value.trim().toLowerCase();
    const members = state.debriefMembers.filter((member) => (
      !query || `${member.member_name} ${member.user_id}`.toLowerCase().includes(query)
    ));
    document.getElementById("debrief-progress-count").textContent =
      `${formatNumber(members.length)} of ${formatNumber(state.debriefMembers.length)} participants`;
    const progressCell = (progress, unavailableLabel) => {
      if (!progress) return `<span class="muted">${escapeHtml(unavailableLabel || "Not started")}</span>`;
      return `<progress class="debrief-progress-bar" max="100" value="${progress.progress_percent}">${progress.progress_percent}%</progress>
        <strong>${formatNumber(progress.slide)} / ${formatNumber(progress.total)}</strong>
        <small>${progress.completed ? "Complete" : `${progress.progress_percent}%`}</small>`;
    };
    const combinedProgress = (member) => {
      const s = member.server;
      const p = member.personal;
      if (s && p) {
        const slide = s.slide + p.slide;
        const total = s.total + p.total;
        return { slide, total, progress_percent: Math.round((slide / total) * 100), completed: s.completed && p.completed };
      }
      return p || s || null;
    };
    const container = document.getElementById("debrief-progress-table");
    container.innerHTML = members.length ? `
      <table class="data-table">
        <thead><tr><th>Member</th><th>Server</th><th>Personal</th><th>Combined</th><th>N's final message</th><th>Last active</th></tr></thead>
        <tbody>${members.map((member) => `
          <tr>
            <td><span class="table-member">${memberAvatar({ display_name: member.member_name, avatar_url: member.avatar_url })}<span>${escapeHtml(member.member_name)}</span></span></td>
            <td>${progressCell(member.server, "Not started")}</td>
            <td>${progressCell(member.personal, member.personal_available === false ? "No personal page" : "Not started")}</td>
            <td>${progressCell(combinedProgress(member), "Not started")}</td>
            <td>${member.n_final_message_access === true ? "✅ Yes" : (member.n_final_message_access === false ? "No" : "—")}</td>
            <td>${member.updated_at ? new Date(Number(member.updated_at) * 1000).toLocaleString() : "—"}</td>
          </tr>
        `).join("")}</tbody>
      </table>
    ` : renderEmpty("No members have opened the debrief yet.");
  }

  state.siteContent = null;
  state.siteGenerated = null;
  state.siteSection = "hero";

  let formsState = { forms: [] };
  let formsDirty = false;
  let siteDirty = false;
  const openForms = new Set([0]);

function formsDefaultQuestion() {
  return { id: "new_question_" + Date.now(), type: "text", label: "New question", required: false, placeholder: "", maxLength: null, validation: "", options: [] };
}

function renderForms() {
  const host = document.getElementById("forms-editor");
  const json = document.getElementById("forms-json");
  if (!host) return;
  const forms = formsState.forms || [];
  const field = (label, attr, key, value) => `<label class="field-label">${label}<input ${attr}="${key}" value="${escapeHtml(value ?? "")}"></label>`;
  const select = (label, attr, key, value, options) => `<label class="field-label">${label}<select ${attr}="${key}">${options.map(([v, text]) => `<option value="${v}" ${v === value ? "selected" : ""}>${text}</option>`).join("")}</select></label>`;
  host.innerHTML = forms.map((form, fi) => `
    <details class="form-card" ${openForms.has(fi) ? "open" : ""} data-form-card="${fi}">
      <summary><strong>${escapeHtml(form.name || form.id)}</strong> <span class="muted">${(form.questions || []).length} questions${form.enabled === false ? " · off" : ""}</span></summary>
      <div class="field-row">
        ${field("Name", "data-form-name", fi, form.name)}
        ${field("ID (used in the link)", "data-form-id", fi, form.id)}
      </div>
      ${field("Description", "data-form-desc", fi, form.description)}
      <label class="check-row"><input type="checkbox" data-form-enabled="${fi}" ${form.enabled !== false ? "checked" : ""}> Accepting submissions</label>
      ${(form.questions || []).map((q, qi) => `
        <fieldset class="question-card">
          <legend>Question ${qi + 1}</legend>
          ${field("Question", "data-q-label", `${fi}:${qi}`, q.label)}
          ${field("Help text", "data-q-desc", `${fi}:${qi}`, q.description)}
          <div class="field-row">
            ${select("Answer type", "data-q-type", `${fi}:${qi}`, q.type || "text", [["text", "Short text"], ["textarea", "Long text"], ["number", "Number"], ["select", "Choose one"], ["checkbox", "Checkbox"], ["timezone", "Timezone"]])}
            ${select("Shown on intro", "data-q-pub", `${fi}:${qi}`, q.published === true ? "true" : "false", [["false", "No, staff only"], ["true", "Yes, public"]])}
            ${select("Check", "data-q-val", `${fi}:${qi}`, q.validation || "", [["", "None"], ["age", "Age"], ["birthday", "Birthday"], ["reddit", "Reddit name"], ["url", "Link"]])}
          </div>
          <details><summary class="muted">More</summary>
            <div class="field-row">
              ${field("ID", "data-q-id", `${fi}:${qi}`, q.id)}
              ${field("Placeholder", "data-q-ph", `${fi}:${qi}`, q.placeholder)}
              ${field("Max length", "data-q-max", `${fi}:${qi}`, q.maxLength)}
            </div>
            ${field("Options for Choose one, separated by commas", "data-q-opt", `${fi}:${qi}`, (q.options || []).join(", "))}
          </details>
          <div class="field-actions">
            <label class="check-row"><input type="checkbox" data-q-req="${fi}:${qi}" ${q.required ? "checked" : ""}> Required</label>
            <button class="button secondary" type="button" data-q-del="${fi}:${qi}">Remove</button>
          </div>
        </fieldset>`).join("")}
      <div class="field-actions">
        <button class="button secondary" type="button" data-form-add-q="${fi}">+ Question</button>
        <button class="button secondary" type="button" data-form-del="${fi}">Delete form</button>
      </div>
    </details>`).join("") + `<div><button class="button secondary" type="button" id="forms-add-form">+ New form</button></div>`;
  if (json) json.value = JSON.stringify(formsState, null, 2);
  host.querySelectorAll("[data-form-card]").forEach(el=>el.addEventListener("toggle", ()=>{el.open ? openForms.add(+el.dataset.formCard) : openForms.delete(+el.dataset.formCard);}));
  host.querySelectorAll("[data-q-desc]").forEach(el=>el.addEventListener("input", e=>{const [fi,qi]=el.dataset.qDesc.split(":").map(Number); formsState.forms[fi].questions[qi].description=e.target.value;}));
  host.querySelectorAll("[data-q-pub]").forEach(el=>el.addEventListener("change", e=>{const [fi,qi]=el.dataset.qPub.split(":").map(Number); formsState.forms[fi].questions[qi].published=e.target.value==="true";}));

  host.querySelectorAll("[data-form-id]").forEach(el=>el.addEventListener("input", e=>{formsState.forms[+el.dataset.formId].id=e.target.value;}));
  host.querySelectorAll("[data-form-name]").forEach(el=>el.addEventListener("input", e=>{formsState.forms[+el.dataset.formName].name=e.target.value;}));
  host.querySelectorAll("[data-form-desc]").forEach(el=>el.addEventListener("input", e=>{formsState.forms[+el.dataset.formDesc].description=e.target.value;}));
  host.querySelectorAll("[data-form-enabled]").forEach(el=>el.addEventListener("change", e=>{formsState.forms[+el.dataset.formEnabled].enabled=e.target.checked;}));
  host.querySelectorAll("[data-form-add-q]").forEach(el=>el.addEventListener("click", ()=>{formsState.forms[+el.dataset.formAddQ].questions.push(formsDefaultQuestion()); renderForms();}));
  host.querySelectorAll("[data-form-del]").forEach(el=>el.addEventListener("click", ()=>{if(!confirm("Delete this form? This takes effect when you save.")) return; formsState.forms.splice(+el.dataset.formDel,1); openForms.clear(); renderForms();}));
  host.querySelectorAll("[data-q-label]").forEach(el=>el.addEventListener("input", e=>{const [fi,qi]=el.dataset.qLabel.split(":").map(Number); formsState.forms[fi].questions[qi].label=e.target.value;}));
  host.querySelectorAll("[data-q-id]").forEach(el=>el.addEventListener("input", e=>{const [fi,qi]=el.dataset.qId.split(":").map(Number); formsState.forms[fi].questions[qi].id=e.target.value;}));
  host.querySelectorAll("[data-q-type]").forEach(el=>el.addEventListener("change", e=>{const [fi,qi]=el.dataset.qType.split(":").map(Number); formsState.forms[fi].questions[qi].type=e.target.value;}));
  host.querySelectorAll("[data-q-ph]").forEach(el=>el.addEventListener("input", e=>{const [fi,qi]=el.dataset.qPh.split(":").map(Number); formsState.forms[fi].questions[qi].placeholder=e.target.value;}));
  host.querySelectorAll("[data-q-val]").forEach(el=>el.addEventListener("change", e=>{const [fi,qi]=el.dataset.qVal.split(":").map(Number); formsState.forms[fi].questions[qi].validation=e.target.value;}));
  host.querySelectorAll("[data-q-max]").forEach(el=>el.addEventListener("input", e=>{const [fi,qi]=el.dataset.qMax.split(":").map(Number); const v=e.target.value.trim(); formsState.forms[fi].questions[qi].maxLength=v?parseInt(v,10):null;}));
  host.querySelectorAll("[data-q-req]").forEach(el=>el.addEventListener("change", e=>{const [fi,qi]=el.dataset.qReq.split(":").map(Number); formsState.forms[fi].questions[qi].required=e.target.checked;}));
  host.querySelectorAll("[data-q-opt]").forEach(el=>el.addEventListener("input", e=>{const [fi,qi]=el.dataset.qOpt.split(":").map(Number); formsState.forms[fi].questions[qi].options=e.target.value.split(",").map(s=>s.trim()).filter(Boolean);}));
  host.querySelectorAll("[data-q-del]").forEach(el=>el.addEventListener("click", ()=>{const [fi,qi]=el.dataset.qDel.split(":").map(Number); formsState.forms[fi].questions.splice(qi,1); renderForms();}));
  const addForm=document.getElementById("forms-add-form");
  if(addForm) addForm.onclick=()=>{formsState.forms.push({id:"new-form-"+Date.now(),name:"New form",enabled:true,description:"",questions:[formsDefaultQuestion()]}); openForms.add(formsState.forms.length-1); renderForms();};
}

let staffRolesState = {roles: []};
let staffRolesDirty = false;

function renderStaffRoles() {
  const body = document.getElementById("staff-roles-body");
  if (!body) return;
  body.innerHTML = "";
  staffRolesState.roles.forEach((r, i) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><input data-staff-role-id="${i}" value="${escapeHtml(String(r.id || ""))}" placeholder="123456789012345678" style="width:100%"></td>
      <td><input data-staff-role-label="${i}" value="${escapeHtml(String(r.label || ""))}" placeholder="Moderator" style="width:100%"></td>
      <td><button class="button secondary" data-staff-role-del="${i}" type="button">Remove</button></td>`;
    body.appendChild(tr);
  });
  body.querySelectorAll("[data-staff-role-id]").forEach(el => el.addEventListener("input", e => { staffRolesState.roles[+el.dataset.staffRoleId].id = e.target.value.trim(); staffRolesDirty = true; }));
  body.querySelectorAll("[data-staff-role-label]").forEach(el => el.addEventListener("input", e => { staffRolesState.roles[+el.dataset.staffRoleLabel].label = e.target.value; staffRolesDirty = true; }));
  body.querySelectorAll("[data-staff-role-del]").forEach(el => el.addEventListener("click", () => { staffRolesState.roles.splice(+el.dataset.staffRoleDel, 1); staffRolesDirty = true; renderStaffRoles(); }));
  const status = document.getElementById("staff-roles-status");
  if (status && !status.dataset.sticky) status.textContent = `${staffRolesState.roles.length} role(s).`;
}

async function loadStaffRoles() {
  if (staffRolesDirty) { renderStaffRoles(); return; }
  try {
    const res = await api("/api/site/staff-roles");
    staffRolesState = res && Array.isArray(res.roles) ? res : {roles: []};
    renderStaffRoles();
    const status = document.getElementById("staff-roles-status");
    if (status) { status.dataset.sticky = ""; status.textContent = `${staffRolesState.roles.length} role(s) loaded.`; }
  } catch (err) {
    const status = document.getElementById("staff-roles-status");
    if (status) status.textContent = "Couldn't load staff roles.";
  }
}

document.addEventListener("click", async (e) => {
  const t = e.target;
  if (!(t instanceof HTMLElement)) return;
  if (t.id === "staff-roles-add") {
    staffRolesState.roles.push({id: "", label: ""});
    staffRolesDirty = true;
    renderStaffRoles();
  }
  if (t.id === "staff-roles-save") {
    t.setAttribute("disabled","true");
    const status = document.getElementById("staff-roles-status");
    try {
      const res = await api("/api/site/staff-roles", {method:"PUT", body: JSON.stringify(staffRolesState)});
      staffRolesState = res.data || staffRolesState;
      staffRolesDirty = false;
      renderStaffRoles();
      if (status) status.textContent = res.published ? "Saved. The site will use these roles." : "Saved on the bot, but the site couldn't be reached. Save again to retry.";
    } catch (err) { showToast(err.message || "Save failed", true); if (status) status.textContent = err.message || "Save failed."; }
    finally { t.removeAttribute("disabled"); }
  }
});

async function loadForms() {
  if (formsDirty) {
    renderForms();
    document.getElementById("forms-status").textContent = "You have unsaved changes.";
    return;
  }
  const res = await api("/api/forms");
  formsState = res && Array.isArray(res.forms) ? res : {forms:[]};
  renderForms();
  const status=document.getElementById("forms-status"); if(status) status.textContent = `${formsState.forms.length} form(s) loaded.`;
}

document.addEventListener("click", async (e) => {
  const t = e.target;
  if (!(t instanceof HTMLElement)) return;
  if (t.id === "forms-save") {
    t.setAttribute("disabled","true");
    try {
      const res = await api("/api/forms", {method:"PUT", body: JSON.stringify(formsState)});
      formsState = res.data || formsState;
      formsDirty = false;
      renderForms();
      const status=document.getElementById("forms-status"); if(status) status.textContent = res.published ? "Saved. The site uses these now." : "Saved on the bot, but the site couldn't be reached. Save again to retry.";
    } catch (err) { showToast(err.message || "Save failed", true); }
    finally { t.removeAttribute("disabled"); }
  }
  if (t.id === "forms-apply-json") {
    try { formsState = JSON.parse(document.getElementById("forms-json").value || "{}"); formsDirty = true; renderForms(); } catch(err){ showToast("That isn't valid JSON.", true); }
  }
});

async function loadSite() {
    const [status, contentResp] = await Promise.all([
      api("/api/site/status"),
      api("/api/site/content").catch(() => ({ content: null, generated: null })),
    ]);
    state.siteStatus = status;
    if (contentResp && !siteDirty) {
      const nextContent = contentResp.content;
      if (nextContent && typeof nextContent === "object" && Object.keys(nextContent).length > 0) {
        state.siteContent = nextContent;
      } else if (!state.siteContent) {
        state.siteContent = {};
      }
      state.siteGenerated = contentResp.generated || state.siteGenerated || {};
    }
    renderSite();
    if (!siteDirty) renderSiteEditor(); // redrawing would wipe what's been typed
    loadStaffRoles();
  }

  // Refreshes deploy progress only, so unsaved text in the editor survives
  async function refreshSiteStatus() {
    state.siteStatus = await api("/api/site/status");
    renderSite();
  }

  function siteSections() {
    return [
      ["hero", "Hero"],
      ["about", "About"],
      ["features", "Features"],
      ["testimonials", "Testimonials"],
      ["rules", "Rules"],
      ["join", "Join"],
      ["server", "Server & Theme"],
      ["raw", "Raw JSON"],
    ];
  }

  function renderSiteEditor() {
    const content = state.siteContent || {};
    const list = document.getElementById("site-section-list");
    const editor = document.getElementById("site-section-editor");
    if (!list || !editor) return;
    list.innerHTML = siteSections().map(([id, label]) => `
      <button type="button" class="button secondary ${state.siteSection===id?"active":""}" data-site-section="${id}" style="justify-content:flex-start;${state.siteSection===id?"border-color:var(--mint);color:var(--mint);":""}">${label}</button>
    `).join("");

    const s = content[state.siteSection] || {};
    const esc = (v) => escapeHtml(String(v ?? ""));
    const input = (label, path, value, type="text") => `<label class="field-label">${label}<input type="${type}" data-site-path="${esc(path)}" value="${esc(value)}"></label>`;
    const choose = (label, path, value, options) => `<label class="field-label">${label}<select data-site-path="${esc(path)}">${options.map(([v, text]) => `<option value="${v}" ${v === value ? "selected" : ""}>${text}</option>`).join("")}</select></label>`;
    const area = (label, path, value, rows=4) => `<label class="field-label">${label}<textarea rows="${rows}" data-site-path="${esc(path)}">${esc(value)}</textarea></label>`;

    const renderCards = (arrPath, cards, fields) => {
      const arr = Array.isArray(cards) ? cards : [];
      return `
        <div class="stack" style="display:grid;gap:12px;">
          ${arr.map((card, i) => `
            <div class="panel" style="padding:12px;">
              <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;margin-bottom:8px;">
                <strong>Item ${i+1}</strong>
                <div style="display:flex;gap:6px;">
                  <button type="button" class="button secondary" data-site-move="${esc(arrPath)}:${i}:up">↑</button>
                  <button type="button" class="button secondary" data-site-move="${esc(arrPath)}:${i}:down">↓</button>
                  <button type="button" class="button secondary" data-site-remove="${esc(arrPath)}:${i}">Remove</button>
                </div>
              </div>
              <div class="form-grid" style="display:grid;gap:10px;">
                ${fields.map(([label,key,kind]) => kind==="textarea"
                  ? area(label, `${arrPath}.${i}.${key}`, card?.[key] ?? "")
                  : input(label, `${arrPath}.${i}.${key}`, card?.[key] ?? "")).join("")}
              </div>
            </div>`).join("")}
          <button type="button" class="button secondary" data-site-add="${esc(arrPath)}">+ Add item</button>
        </div>`;
    };

    let html = "";
    if (state.siteSection === "hero") {
      const h = content.hero || {};
      const stats = Array.isArray(h.stats) ? h.stats : [];
      html = `
        <div class="form-grid" style="display:grid;gap:12px;">
          ${input("Eyebrow", "hero.eyebrow", h.eyebrow)}
          ${input("Title", "hero.title", h.title)}
          ${area("Subtitle", "hero.subtitle", h.subtitle, 3)}
          ${input("Primary CTA label", "hero.primaryCta.label", h.primaryCta?.label)}
          ${input("Primary CTA link", "hero.primaryCta.href", h.primaryCta?.href)}
          ${input("Secondary CTA label", "hero.secondaryCta.label", h.secondaryCta?.label)}
          ${input("Secondary CTA link", "hero.secondaryCta.href", h.secondaryCta?.href)}
          ${choose("Member count", "hero.memberCount.mode", h.memberCount?.mode || "auto", [["auto", "Live from Discord"], ["manual", "Set by hand"]])}
          ${input("Manual member count", "hero.memberCount.manual", h.memberCount?.manual, "number")}
          ${input("Round to", "hero.memberCount.roundTo", h.memberCount?.roundTo ?? 25, "number")}
          <h4>Stats</h4>
          ${renderCards("hero.stats", stats, [["Label","label","text"],["Value","value","text"]])}
        </div>`;
    } else if (state.siteSection === "about" || state.siteSection === "features") {
      const sec = content[state.siteSection] || {};
      const fields = state.siteSection === "features"
        ? [["Title","title","text"],["Description","description","textarea"],["Tags (comma separated)","tags","text"]]
        : [["Title","title","text"],["Description","description","textarea"]];
      const cards = (sec.cards || []).map((c) => ({...c, tags: Array.isArray(c.tags) ? c.tags.join(", ") : (c.tags || "")}));
      html = `
        <div class="form-grid" style="display:grid;gap:12px;">
          ${input("Eyebrow", `${state.siteSection}.eyebrow`, sec.eyebrow)}
          ${input("Title", `${state.siteSection}.title`, sec.title)}
          ${area("Subtitle", `${state.siteSection}.subtitle`, sec.subtitle, 3)}
          <h4>Cards</h4>
          ${renderCards(`${state.siteSection}.cards`, cards, fields)}
        </div>`;
    } else if (state.siteSection === "testimonials") {
      const sec = content.testimonials || {};
      html = `
        <div class="form-grid" style="display:grid;gap:12px;">
          ${input("Eyebrow", "testimonials.eyebrow", sec.eyebrow)}
          ${input("Title", "testimonials.title", sec.title)}
          <p class="muted">Set a Discord User ID to auto-sync name/avatar on Publish/Sync. Quote and member-since are editable.</p>
          <h4>Testimonials</h4>
          ${renderCards("testimonials.items", sec.items || [], [["User ID","userId","text"],["Name (fallback)","name","text"],["Member since","memberSince","text"],["Quote","quote","textarea"],["Image URL (fallback)","image","text"]])}
        </div>`;
    } else if (state.siteSection === "rules") {
      const sec = content.rules || {};
      html = `
        <div class="form-grid" style="display:grid;gap:12px;">
          ${input("Eyebrow", "rules.eyebrow", sec.eyebrow)}
          ${input("Title", "rules.title", sec.title)}
          ${area("Subtitle", "rules.subtitle", sec.subtitle, 3)}
          ${choose("Rules shown", "rules.mode", sec.mode || "config", [["config", "From Rules & enforcement"], ["manual", "The items below"]])}
                    <h4>Manual rule items</h4>
          ${renderCards("rules.items", sec.items || [], [["Title","title","text"],["Description","description","textarea"]])}
        </div>`;
    } else if (state.siteSection === "join") {
      const sec = content.join || {};
      html = `
        <div class="form-grid" style="display:grid;gap:12px;">
          ${input("Eyebrow", "join.eyebrow", sec.eyebrow)}
          ${input("Title", "join.title", sec.title)}
          ${area("Subtitle", "join.subtitle", sec.subtitle, 3)}
          ${input("Button label", "join.buttonLabel", sec.buttonLabel)}
          ${input("Secondary label", "join.secondaryLabel", sec.secondaryLabel)}
          ${input("Secondary link", "join.secondaryHref", sec.secondaryHref)}
          ${area("Note", "join.note", sec.note, 2)}
        </div>`;
    } else if (state.siteSection === "server") {
      const srv = content.server || {};
      const theme = content.theme || {};
      html = `
        <div class="form-grid" style="display:grid;gap:12px;">
          ${input("Guild ID", "server.guildId", srv.guildId)}
          ${input("Server name", "server.name", srv.name)}
          ${input("Invite URL", "server.inviteUrl", srv.inviteUrl)}
          ${choose("Theme", "theme.mode", theme.mode || "adaptive", [["adaptive", "Follow the server icon"], ["fixed", "Fixed accent hue"]])}
          ${input("Accent hue (0-360)", "theme.accentHue", theme.accentHue ?? 97, "number")}
          <p class="muted">Adaptive mode picks site accent from the synced server icon (like the dashboard). Fixed mode uses the accent hue.</p>
          <p class="muted">Generated server data: ${esc(state.siteGenerated?.server?.name || "")} · members ${esc(state.siteGenerated?.server?.memberCountDisplay || "")} · icon ${state.siteGenerated?.server?.iconUrl ? "synced" : "none"}</p>
                  </div>`;
    } else if (state.siteSection === "raw") {
      html = `
        <div class="form-grid" style="display:grid;gap:12px;">
          <p class="muted">Advanced: edit full site content JSON.</p>
          <textarea id="site-raw-json" rows="24" style="width:100%;font-family:ui-monospace,monospace;">${esc(JSON.stringify(content, null, 2))}</textarea>
          <button type="button" class="button secondary" id="site-raw-apply">Apply JSON to editor</button>
        </div>`;
    }
    editor.innerHTML = html;
  }

  function setByPath(obj, path, value) {
    const parts = path.split(".");
    let cur = obj;
    for (let i = 0; i < parts.length - 1; i++) {
      const k = parts[i];
      const next = parts[i+1];
      const isIndex = /^\d+$/.test(next);
      if (cur[k] == null || typeof cur[k] !== "object") cur[k] = isIndex ? [] : {};
      cur = cur[k];
    }
    cur[parts[parts.length - 1]] = value;
  }
  function getByPath(obj, path) {
    return path.split(".").reduce((a,k)=> (a==null?undefined:a[k]), obj);
  }

  function collectSiteEditor() {
    if (state.siteSection === "raw") {
      const raw = document.getElementById("site-raw-json");
      if (raw) {
        try { state.siteContent = JSON.parse(raw.value); }
        catch { throw new Error("The raw JSON isn't valid. Fix it first."); }
      }
      return state.siteContent || {};
    }
    const content = JSON.parse(JSON.stringify(state.siteContent || {}));
    document.querySelectorAll("[data-site-path]").forEach((el) => {
      const path = el.dataset.sitePath;
      let value = el.value;
      if (el.type === "number") value = value === "" ? null : Number(value);
      if (path.endsWith(".tags")) value = String(value).split(",").map((s)=>s.trim()).filter(Boolean);
      setByPath(content, path, value);
    });
    // normalize numeric fields
    if (content.hero?.memberCount?.manual != null) content.hero.memberCount.manual = Number(content.hero.memberCount.manual);
    if (content.hero?.memberCount?.roundTo != null) content.hero.memberCount.roundTo = Number(content.hero.memberCount.roundTo);
    if (content.theme?.accentHue != null) content.theme.accentHue = Number(content.theme.accentHue);
    state.siteContent = content;
    return content;
  }

  async function saveSiteContent() {
    if (!state.siteContent || !Object.keys(state.siteContent).length) {
      const contentResp = await api("/api/site/content").catch(() => null);
      if (contentResp?.content && Object.keys(contentResp.content).length) {
        state.siteContent = contentResp.content;
        renderSiteEditor();
      }
    }
    const content = collectSiteEditor();
    if (!content || !content.hero) {
      throw new Error("Site content is empty/invalid; refusing to save. Reload the Site page.");
    }
    await api("/api/site/content", { method: "PUT", body: JSON.stringify({ content }) });
    siteDirty = false;
    showToast("Site content saved.");
  }

  function renderSite() {
    const data = state.siteStatus;
    if (!data) return;
    const link = data.vercel_link || {};
    const envLocal = data.vercel_env_local || {};
    const deploy = data.deploy || {};
    const last = deploy.last || null;
    const linked = data.vercel_linked;
    const linkMode = data.vercel_link_mode || "none";
    const linkLabel = linked ? (linkMode === "project_json" ? "Linked" : "Linked (git/env)") : "Not linked";
    const linkFoot = linked
      ? (link.projectName || link.projectId || (linkMode === "git_or_env" ? "Vercel CLI env/token detected" : "project linked"))
      : "Run vercel link in site/ on the Pi";
    const metrics = [
      { label: "Site folder", value: data.available ? "Present" : "Missing", foot: data.site_dir || "site/", icon: "▣" },
      { label: "Vercel link", value: linkLabel, foot: linkFoot, icon: "◎" },
      { label: "Deploy status", value: deploy.running ? "Running" : (last ? (last.ok ? "Last OK" : "Last failed") : "Idle"), foot: last?.finished_at ? `Finished ${formatDate(last.finished_at, { year: undefined })}` : (deploy.started_at ? `Started ${formatDate(deploy.started_at, { year: undefined })}` : "No deploy yet"), icon: "↻" },
      { label: "Command", value: "site deploy", foot: data.deploy_command || "python -m utils.site.deploy", icon: "⌘" },
    ];
    document.getElementById("site-metrics").innerHTML = metricCards(metrics);

    const detailRows = [
      ["Package", escapeHtml(data.package_name || "(unknown)")],
      ["Site dir", `<code>${escapeHtml(data.site_dir || "")}</code>`],
      ["Vercel project", escapeHtml(link.projectName || link.projectId || (linked ? (linkMode === "git_or_env" ? "linked by git/env (no project.json)" : "linked") : "not linked"))],
      ["Vercel org", escapeHtml(link.orgId || "—")],
      ["Project ID", `<code>${escapeHtml(link.projectId || "—")}</code>`],
      ["Link mode", escapeHtml(linkMode)],
      [".env.local", envLocal.present ? `<code>${escapeHtml(envLocal.path || "")}</code>${envLocal.has_vercel_token ? " (Vercel token present)" : ""}` : "missing"],
      ["Deploy cwd", `<code>${escapeHtml(data.deploy_cwd || "")}</code>`],
      ["Deploy command", `<code>${escapeHtml(data.deploy_command || "")}</code>`],
    ];
    document.getElementById("site-status-detail").innerHTML = `
      <table class="data-table">
        <thead><tr><th>Field</th><th>Value</th></tr></thead>
        <tbody>${detailRows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</tbody>
      </table>`;

    const status = document.getElementById("site-deploy-status");
    if (deploy.running) {
      status.textContent = "Deploy running…";
    } else if (last) {
      status.textContent = last.ok ? `Deploy OK (${last.duration_s}s)` : `Deploy failed (${last.returncode ?? "error"})`;
    } else {
      status.textContent = "No deploy run yet.";
    }
    document.getElementById("site-deploy-output").textContent = last?.output_tail || (deploy.running ? "Deploy started…" : "No deploy output yet.");
    const btn = document.getElementById("site-deploy-run");
    if (btn) btn.disabled = !!deploy.running;
  }

  async function loadStickies() {
    const [stickyResponse, resources] = await Promise.all([
      api(`/api/stickies?${guildQuery()}`),
      api(`/api/resources?${guildQuery()}`),
    ]);
    state.stickies = stickyResponse.stickies;
    const channelSelect = document.getElementById("sticky-channel");
    const textChannels = resources.channels.filter((channel) => ["text", "news"].includes(channel.type));
    const currentValue = channelSelect.value;
    channelSelect.innerHTML = textChannels.length
      ? textChannels.map((channel) => `<option value="${escapeHtml(channel.id)}">#${escapeHtml(channel.name)}</option>`).join("")
      : `<option value="">No text channels available</option>`;
    channelSelect.disabled = !textChannels.length;
    if (textChannels.some((channel) => channel.id === currentValue)) channelSelect.value = currentValue;
    document.getElementById("sticky-count").textContent = `${state.stickies.length} active`;
    const container = document.getElementById("sticky-list");
    container.innerHTML = state.stickies.length ? state.stickies.map((sticky) => `
      <article class="sticky-card">
        <div class="sticky-card-header"><strong>#${escapeHtml(sticky.channel_name)}</strong><span>Last activity ${escapeHtml(formatDate(sticky.last_activity, { year: undefined }))}</span></div>
        <pre>${escapeHtml(sticky.content)}</pre>
        <div class="sticky-card-actions"><a class="button secondary" href="${escapeHtml(sticky.jump_url)}" target="_blank" rel="noopener noreferrer">Open message ↗</a><button class="button secondary" type="button" data-edit-sticky="${escapeHtml(sticky.channel_id)}">Edit</button><button class="button danger" type="button" data-remove-sticky="${escapeHtml(sticky.channel_id)}">Remove</button></div>
      </article>
    `).join("") : renderEmpty("No sticky messages are configured for this server.");
  }

  function resetStickyEditor() {
    document.getElementById("sticky-form").reset();
    document.getElementById("sticky-form").dataset.editingChannel = "";
    document.getElementById("sticky-editor-title").textContent = "Add a sticky message";
    document.getElementById("sticky-editing-label").textContent = "New sticky";
    document.getElementById("sticky-save").textContent = "Save sticky";
    document.getElementById("sticky-cancel-edit").hidden = true;
  }

  async function submitSticky(event) {
    event.preventDefault();
    const form = document.getElementById("sticky-form");
    const channelId = form.dataset.editingChannel || document.getElementById("sticky-channel").value;
    const content = document.getElementById("sticky-content").value.trim();
    if (!channelId || !content) {
      showToast("Choose a text channel and enter sticky content.", true);
      return;
    }
    const button = document.getElementById("sticky-save");
    button.disabled = true;
    try {
      const response = await api(`/api/stickies/${encodeURIComponent(channelId)}`, {
        method: "PUT",
        body: JSON.stringify({ guild_id: currentGuild(), content }),
      });
      showToast(`Sticky message saved in #${response.channel_name}.`);
      resetStickyEditor();
      await loadStickies();
    } catch (error) {
      showToast(error.message, true);
    } finally {
      button.disabled = false;
    }
  }

  async function loadFireboard() {
    const response = await api(`/api/fireboard?${guildQuery()}`);
    state.fireboardEntries = response.entries;
    document.getElementById("fireboard-metrics").innerHTML = metricCards([
      { label: "Featured messages", value: formatNumber(response.entries.length), foot: "Latest 200 recorded entries", icon: "🔥" },
      { label: "Contributors", value: formatNumber(response.leaderboard.length), foot: "Members with at least one fire", icon: "♙" },
      { label: "Top contribution", value: formatNumber(response.leaderboard[0]?.fires || 0), foot: response.leaderboard[0]?.member_name || "No fires recorded yet", icon: "✦" },
      { label: "Server", value: state.guilds.find((guild) => guild.id === currentGuild())?.name || "Selected server", foot: "Fireboard entries saved locally", icon: "◈" },
    ]);
    document.getElementById("fireboard-list").innerHTML = response.entries.length ? response.entries.map((entry) => `
      <article class="fireboard-card">
        <div class="fireboard-card-header">
          <span>${memberAvatar({ display_name: entry.author_name, avatar_url: entry.author_avatar_url })}<strong>${escapeHtml(entry.author_name || "Member not in cache")}</strong></span>
          <span class="fireboard-fire">${escapeHtml(entry.reaction_type)} ${formatNumber(entry.fires)}</span>
        </div>
        <p>${escapeHtml(entry.content || "No text content")}</p>
        ${entry.attachments.length ? `<div class="fireboard-attachments">${entry.attachments.map((url) => `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(url.split("/").pop()?.split("?")[0] || "Attachment")} ↗</a>`).join("")}</div>` : ""}
        <div class="fireboard-card-footer"><span>#${escapeHtml(entry.channel_name || "Channel unavailable")} · ${escapeHtml(entry.created_at ? formatDate(entry.created_at, { year: "numeric" }) : "Date unavailable")}</span><div><a class="button secondary" href="${escapeHtml(entry.jump_url)}" target="_blank" rel="noopener noreferrer">Open source ↗</a><button class="button danger table-action" type="button" data-remove-fire="${escapeHtml(entry.message_id)}">Remove</button></div></div>
      </article>
    `).join("") : renderEmpty("No fireboard messages have been recorded.");
    renderRanking("fireboard-leaderboard", response.leaderboard, (row) => row.member_name || "Member not in cache", (row) => `${formatNumber(row.fires)} reactions`, (row) => formatNumber(row.fires));
  }

  async function removeFireboardEntry(messageId) {
    if (!window.confirm(`Remove fireboard entry for Discord message ${messageId}? This deletes the fireboard repost and its saved reaction records.`)) return;
    try {
      await api(`/api/fireboard/${encodeURIComponent(messageId)}/remove`, {
        method: "POST",
        body: JSON.stringify({ guild_id: currentGuild(), confirm_id: String(messageId) }),
      });
      showToast("Fireboard entry removed.");
      await loadFireboard();
    } catch (error) {
      showToast(error.message, true);
    }
  }

  function openLevelingDialog(userId, memberName) {
    document.getElementById("leveling-form").reset();
    document.getElementById("leveling-member-id").value = userId;
    document.getElementById("leveling-member-name").textContent = memberName;
    updateLevelingFields();
    document.getElementById("leveling-dialog").showModal();
  }

  function updateLevelingFields() {
    const action = document.getElementById("leveling-action").value;
    const isSet = action === "set";
    document.getElementById("leveling-set-fields").hidden = !isSet;
    document.getElementById("leveling-level").required = isSet;
    document.getElementById("leveling-xp").required = isSet;
    document.getElementById("leveling-amount-wrap").hidden = isSet;
    document.getElementById("leveling-amount").required = !isSet;
    document.getElementById("leveling-amount").max = action.endsWith("_xp") ? "10000000000" : "100000";
    document.getElementById("leveling-submit").textContent = isSet ? "Save leveling" : humanize(action);
  }

  async function submitLeveling(event) {
    event.preventDefault();
    const action = document.getElementById("leveling-action").value;
    const userId = document.getElementById("leveling-member-id").value;
    const payload = { guild_id: currentGuild(), action };
    if (action === "set") {
      payload.level = Number(document.getElementById("leveling-level").value);
      payload.xp = Number(document.getElementById("leveling-xp").value);
    } else {
      payload.amount = Number(document.getElementById("leveling-amount").value);
    }
    const button = document.getElementById("leveling-submit");
    button.disabled = true;
    try {
      const result = await api(`/api/leveling/${encodeURIComponent(userId)}`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      document.getElementById("leveling-dialog").close();
      showToast(`${result.member_name}: level ${result.level}, ${formatNumber(result.xp)} XP.`);
      await loadLeveling(state.levelingOffset);
      if (pageIsActive("analytics")) await loadAnalytics();
    } catch (error) {
      showToast(error.message, true);
    } finally {
      button.disabled = false;
    }
  }

  function renderRanking(target, rows, title, detail, value) {
    const container = document.getElementById(target);
    container.innerHTML = rows.length ? rows.map((row, index) => `
      <div class="ranking-row">
        <span class="rank-number">${String(index + 1).padStart(2, "0")}</span>
        <span class="ranking-main"><strong>${escapeHtml(title(row))}</strong><small>${escapeHtml(detail(row))}</small></span>
        <span class="ranking-value">${escapeHtml(value(row))}</span>
      </div>
    `).join("") : renderEmpty("No activity recorded yet.");
  }

  async function loadModeration() {
    const data = await api(`/api/moderation?${guildQuery()}`);
    state.moderationCases = data.modlogs;
    state.warnings = data.warnings;
    state.auditEntries = data.audit;
    const highImpact = data.modlogs.filter((row) => ["ban", "kick"].includes(String(row.action).toLowerCase())).length;
    document.getElementById("moderation-metrics").innerHTML = metricCards([
      { label: "Recent cases", value: formatNumber(data.modlogs.length), foot: "Latest cases in the log", icon: "⚖" },
      { label: "Warnings", value: formatNumber(data.warnings.length), foot: "Latest warning records", icon: "!", },
      { label: "High-impact actions", value: formatNumber(highImpact), foot: "Kicks and bans in recent cases", icon: "↗" },
      { label: "Audit entries", value: formatNumber(data.audit.length), foot: "Actions taken from this panel", icon: "⌕" },
    ]);
    renderCases();
    renderAuditEntries();
  }

  function renderAuditEntries() {
    const container = document.getElementById("moderation-audit-list");
    container.innerHTML = state.auditEntries.length ? state.auditEntries.slice(0, 12).map((row) => `
      <div class="activity-row">
        <span class="activity-symbol">${actionSymbol(row.action)}</span>
        <span class="activity-detail"><strong>${escapeHtml(humanize(row.action))}</strong><small>${escapeHtml(row.details || "No additional details")}</small></span>
        <span class="activity-time">${formatDate(row.timestamp)}</span>
      </div>
    `).join("") : renderEmpty("No dashboard actions recorded yet.");
  }

  function renderCases() {
    const query = document.getElementById("moderation-search").value.trim().toLowerCase();
    const filter = document.getElementById("moderation-filter").value;
    const cases = state.moderationCases.filter((row) => {
      const action = String(row.action || "").toLowerCase();
      const searchText = `${row.member_name || ""} ${row.moderator_name || ""} ${row.reason || ""} ${action}`.toLowerCase();
      return (filter === "all" || action.includes(filter)) && (!query || searchText.includes(query));
    });
    document.getElementById("case-list").innerHTML = cases.length ? cases.map((row) => `
      <article class="case-row">
        <span class="case-icon ${actionTone(row.action)}">${actionSymbol(row.action)}</span>
        <span class="case-person"><strong>${escapeHtml(row.member_name || "Member not in cache")}</strong><small>Case #${escapeHtml(row.case_id)}</small></span>
        <span class="case-action">${escapeHtml(row.action || "Action")}<small class="case-action-meta">${escapeHtml(row.moderator_name || "Moderator unavailable")}</small></span>
        <span class="case-reason" title="${escapeHtml(row.reason || "")}">${escapeHtml(row.reason || "No reason recorded")}</span>
        <time class="case-time" datetime="${escapeHtml(row.timestamp)}">${formatDate(row.timestamp)}</time>
      </article>
    `).join("") : renderEmpty(query || filter !== "all" ? "No cases match these filters." : "No moderation cases recorded yet.");
  }

  async function loadBans(revealPanel = true) {
    const bans = await api(`/api/moderation/bans?${guildQuery()}`);
    state.bans = bans;
    const panel = document.getElementById("bans-panel");
    if (revealPanel) panel.hidden = false;
    document.getElementById("bans-list").innerHTML = bans.length ? bans.map((user) => `
      <article class="ban-card">
        <span class="avatar">${escapeHtml(initials(user.name))}</span>
        <span class="ban-card-copy"><strong>${escapeHtml(user.name)}</strong><small>${escapeHtml(user.reason || "No ban reason recorded")}</small></span>
        <button class="button secondary" type="button" data-unban-id="${escapeHtml(user.id)}" data-unban-name="${escapeHtml(user.name)}">Unban</button>
      </article>
    `).join("") : renderEmpty("No banned users were returned by Discord.");
  }

  function renderTickets() {
    const query = document.getElementById("ticket-search").value.trim().toLowerCase();
    const tickets = state.tickets.filter((ticket) => {
      const matchesStatus = state.ticketFilter === "open" ? !ticket.closed_at
        : state.ticketFilter === "closed" ? Boolean(ticket.closed_at) : true;
      const matchesQuery = !query || `${ticket.owner_name || ""} ${ticket.channel_name || ""} ${ticket.ticket_id}`.toLowerCase().includes(query);
      return matchesStatus && matchesQuery;
    });
    document.getElementById("ticket-result-count").textContent = `${tickets.length} shown`;
    document.querySelectorAll("[data-ticket-filter]").forEach((button) => button.classList.toggle("active", button.dataset.ticketFilter === state.ticketFilter));
    document.getElementById("ticket-list").innerHTML = tickets.length ? tickets.map((ticket) => {
      const isClosed = Boolean(ticket.closed_at);
      const channelName = ticket.channel_name ? `#${ticket.channel_name}` : "Open in Discord";
      const channelLink = ticket.channel_id
        ? `<a href="https://discord.com/channels/${encodeURIComponent(ticket.guild_id)}/${encodeURIComponent(ticket.channel_id)}" target="_blank" rel="noopener noreferrer">${escapeHtml(channelName)} ↗</a>`
        : "Channel unavailable";
      return `
        <article class="ticket-card ${isClosed ? "closed" : ""}">
          <div class="ticket-card-top"><span class="ticket-number">Ticket #${escapeHtml(ticket.ticket_id)}</span><span class="ticket-status ${isClosed ? "closed" : ""}">${isClosed ? "Resolved" : "Open"}</span></div>
          <h3>${escapeHtml(ticket.owner_name || "Member not in cache")}</h3>
          <p>Opened ${formatDate(ticket.created_at, { year: "numeric" })}</p>
          <div class="ticket-card-meta"><span>${channelLink}</span><span>${isClosed ? `Closed ${formatDate(ticket.closed_at)}` : "Awaiting resolution"}</span></div>
          ${isClosed ? "" : `<button class="button secondary close-ticket" type="button" data-close-ticket="${escapeHtml(ticket.ticket_id)}" data-close-owner="${escapeHtml(ticket.owner_name || "this member")}" data-close-channel="${escapeHtml(ticket.channel_name || "ticket channel")}">Mark resolved</button>`}
        </article>
      `;
    }).join("") : renderEmpty(state.ticketFilter === "open" ? "Nothing waiting in the queue. Nice work." : "No tickets match this view.");
  }

  async function loadTickets() {
    const response = await api(`/api/tickets?${guildQuery()}`);
    state.tickets = response.tickets;
    const open = state.tickets.filter((ticket) => !ticket.closed_at).length;
    const closed = state.tickets.length - open;
    document.getElementById("ticket-summary").innerHTML = metricCards([
      { label: "Open conversations", value: formatNumber(open), foot: "Need a reply or resolution", icon: "◷" },
      { label: "Resolved", value: formatNumber(closed), foot: "Closed tickets in the latest 200", icon: "✓" },
      { label: "Queue size", value: formatNumber(state.tickets.length), foot: "Tickets currently in the database view", icon: "▤" },
      { label: "Server", value: state.guilds.find((guild) => guild.id === currentGuild())?.name || "Selected server", foot: "Ticket channels are managed by Discord", icon: "◈" },
    ]);
    document.getElementById("ticket-nav-count").textContent = String(open);
    renderTickets();
  }

  async function confirmTicketClose(ticket) {
    state.closingTicket = ticket;
    document.getElementById("ticket-close-description").textContent = `Resolve ticket #${ticket.ticketId} for ${ticket.owner}? The Discord channel “${ticket.channel}” will be deleted.`;
    document.getElementById("ticket-close-confirm").checked = false;
    document.getElementById("ticket-confirm").disabled = true;
    document.getElementById("ticket-dialog").showModal();
  }

  async function submitTicketClose(event) {
    event.preventDefault();
    const ticket = state.closingTicket;
    if (!ticket || !document.getElementById("ticket-close-confirm").checked) return;
    const button = document.getElementById("ticket-confirm");
    button.disabled = true;
    try {
      await api(`/api/tickets/${encodeURIComponent(ticket.ticketId)}/close`, {
        method: "POST",
        body: JSON.stringify({ confirm_id: String(ticket.ticketId) }),
      });
      document.getElementById("ticket-dialog").close();
      state.closingTicket = null;
      showToast(`Ticket #${ticket.ticketId} marked resolved.`);
      await loadTickets();
    } catch (error) {
      showToast(error.message, true);
    } finally {
      button.disabled = !document.getElementById("ticket-close-confirm").checked;
    }
  }

  async function loadLogs() {
    const response = await api("/api/logs?limit=250");
    state.logLines = response.lines;
    document.getElementById("log-meta").textContent = response.present
      ? `${formatNumber(response.size_bytes)} bytes · ${response.truncated ? "latest lines shown" : "complete file"}`
      : "bot.log is not present at the project root.";
    renderLogs();
  }

  function getLogLevel(line) {
    if (/\b(CRITICAL|FATAL|ERROR)\b/i.test(line)) return "error";
    if (/\b(WARNING|WARN)\b/i.test(line)) return "warning";
    if (/\b(INFO)\b/i.test(line)) return "info";
    return "other";
  }

  function renderLogs() {
    const query = document.getElementById("logs-search").value.trim().toLowerCase();
    const level = document.getElementById("logs-level").value;
    const visible = state.logLines.filter((line) => {
      const foundLevel = getLogLevel(line);
      return (!query || line.toLowerCase().includes(query))
        && (level === "all" || (level === "info" ? foundLevel === "info" || foundLevel === "other" : foundLevel === level));
    });
    document.getElementById("log-visible-count").textContent = `${visible.length} of ${state.logLines.length} lines`;
    document.getElementById("log-output").innerHTML = visible.length ? visible.map((line) => {
      const severity = getLogLevel(line);
      return `<div class="log-entry ${severity}"><span class="log-level">${severity === "other" ? "Log" : severity}</span><span class="log-message">${escapeHtml(line)}</span></div>`;
    }).join("") : renderEmpty("No log lines match these filters.");
  }

  function updateLogRefresh() {
    window.clearInterval(logRefreshTimer);
    logRefreshTimer = null;
    if (pageIsActive("logs") && document.getElementById("logs-auto-refresh").checked) {
      logRefreshTimer = window.setInterval(() => loadLogs().catch((error) => showToast(error.message, true)), 15000);
    }
  }

  function humanize(value) {
    return String(value)
      .replace(/_/g, " ")
      .replace(/\bid\b/gi, "ID")
      .replace(/\bxp\b/gi, "XP")
      .replace(/\b\w/g, (letter) => letter.toUpperCase());
  }

  function configResourceKind(path) {
    const value = path.join(".").toLowerCase();
    if (value.includes("category")) return "category";
    if (value.includes("channel")) return "channel";
    if (value.includes("role")) return "role";
    return null;
  }

  function configPathAttribute(path) {
    return `data-config-path="${escapeHtml(JSON.stringify(path))}"`;
  }

  function resourceOptions(kind, currentValue) {
    const choices = kind === "role"
      ? state.configResources.roles
      : state.configResources.channels.filter((channel) => (
        kind === "category" ? channel.type === "category" : !["category", "voice", "stage_voice"].includes(channel.type)
      ));
    const ids = new Set(choices.map((item) => String(item.id)));
    const current = currentValue == null ? "" : String(currentValue);
    const missing = current && current !== "0" && !ids.has(current);
    return { choices, current, missing };
  }

  function renderResourceField(path, value, kind) {
    const { choices, current, missing } = resourceOptions(kind, value);
    const label = humanize(path.at(-1));
    const valueType = typeof value;
    const options = choices.map((item) => `<option value="${escapeHtml(item.id)}" ${String(item.id) === current ? "selected" : ""}>${escapeHtml(kind === "channel" ? `#${item.name}` : item.name)}</option>`).join("");
    const missingOption = missing ? `<option value="${escapeHtml(current)}" selected>Current selection · unavailable</option>` : "";
    return `
      <label class="config-field"><span>${escapeHtml(label)}</span>
        <select ${configPathAttribute(path)} data-config-type="resource" data-value-type="${valueType}">
          <option value="${valueType === "number" ? "0" : ""}" ${!current || current === "0" ? "selected" : ""}>Not set</option>
          ${missingOption}${options}
        </select>
      </label>
    `;
  }

  function renderConfigValue(key, value, path) {
    const label = humanize(key);
    if (typeof value === "string" && value === "[hidden]") {
      const inputId = `secret-${path.map(String).join("-").replace(/[^a-zA-Z0-9_-]/g, "_")}`;
      return `
        <label class="config-field config-secret">
          <span>${escapeHtml(label)}<small>Secret is hidden. Leave blank to keep unchanged.</small></span>
          <div class="secret-input-row">
            <input id="${escapeHtml(inputId)}" type="password" autocomplete="off" placeholder="Leave blank to keep unchanged"
              ${configPathAttribute(path)} data-config-type="secret" data-value-type="string" value="">
            <button class="button secondary secret-toggle" type="button" data-secret-toggle="${escapeHtml(inputId)}">Show</button>
          </div>
        </label>
      `;
    }
    if (Array.isArray(value) && value.some((item) => (item && typeof item === "object") || String(item).includes("\n"))) {
      return `<label class="config-field"><span>${escapeHtml(label)}<small>JSON list</small></span><textarea rows="6" ${configPathAttribute(path)} data-config-type="json">${escapeHtml(JSON.stringify(value, null, 2))}</textarea></label>`;
    }
    if (Array.isArray(value)) {
      const type = value.length ? typeof value[0] : "string";
      const likelyIdArray = (type === "number" || ["staff_roles", "lockdown_categories_exclude"].includes(key));
      const kind = likelyIdArray ? configResourceKind(path) : null;
      const itemType = ["staff_roles", "lockdown_categories_exclude"].includes(key) ? "number" : type;
      if (kind && itemType === "number") {
        const { choices } = resourceOptions(kind, "");
        const availableIds = new Set(choices.map((item) => String(item.id)));
        const missingIds = [...new Set(value.map(String).filter((id) => !availableIds.has(id)))];
        const missingOptions = missingIds.map((id) => `<option value="${escapeHtml(id)}" selected>Saved selection · unavailable</option>`).join("");
        return `
          <label class="config-field"><span>${escapeHtml(label)}<small>Hold Ctrl or ⌘ to select multiple.</small></span>
            <select multiple class="config-multi-select" ${configPathAttribute(path)} data-config-type="resource-array" data-value-type="${itemType}">
              ${missingOptions}
              ${choices.map((item) => `<option value="${escapeHtml(item.id)}" ${value.map(String).includes(String(item.id)) ? "selected" : ""}>${escapeHtml(kind === "channel" ? `#${item.name}` : item.name)}</option>`).join("")}
            </select>
          </label>
        `;
      }
      return `
        <label class="config-field"><span>${escapeHtml(label)}<small>One item per line</small></span>
          <textarea rows="${Math.min(5, Math.max(2, value.length + 1))}" ${configPathAttribute(path)} data-config-type="array" data-item-type="${type}">${escapeHtml(value.join("\n"))}</textarea>
        </label>
      `;
    }
    if (value && typeof value === "object") {
      const children = Object.entries(value).map(([childKey, childValue]) => renderConfigValue(childKey, childValue, [...path, childKey])).join("");
      const open = path.length === 1 && key !== "commands" && Object.keys(value).length < 10;
      return `
        <details class="config-group" ${open ? "open" : ""}>
          <summary>${escapeHtml(label)}<small>${Object.keys(value).length} settings</small></summary>
          <div class="config-group-content">${children}</div>
        </details>
      `;
    }
    if (typeof value === "boolean") {
      return `<label class="config-toggle"><span>${escapeHtml(label)}</span><input type="checkbox" ${configPathAttribute(path)} data-config-type="boolean" ${value ? "checked" : ""}></label>`;
    }
    const resourceKind = configResourceKind(path);
    if (resourceKind && (typeof value === "number" || (typeof value === "string" && /^\d+$/.test(value)))) {
      return renderResourceField(path, value, resourceKind);
    }
    const valueType = typeof value;
    const isLong = typeof value === "string" && (value.length > 70 || value.includes("\n"));
    if (isLong) {
      return `<label class="config-field"><span>${escapeHtml(label)}</span><textarea rows="3" ${configPathAttribute(path)} data-config-type="scalar" data-value-type="${valueType}">${escapeHtml(value)}</textarea></label>`;
    }
    return `<label class="config-field"><span>${escapeHtml(label)}</span><input type="${valueType === "number" ? "number" : "text"}" ${configPathAttribute(path)} data-config-type="scalar" data-value-type="${valueType}" value="${escapeHtml(value)}"></label>`;
  }

  function renderConfigSections() {
    const container = document.getElementById("config-sections");
    if (!state.configDraft) {
      container.innerHTML = renderEmpty("Configuration is not available.");
      return;
    }
    container.innerHTML = Object.entries(state.configDraft).map(([section, values], index) => {
      const summary = typeof values === "object" && values ? Object.keys(values).length : 0;
      const fields = Object.entries(values || {}).map(([key, value]) => renderConfigValue(key, value, [section, key])).join("");
      return `
        <details class="config-section" ${index === 0 || ["moderation", "ticket", "leveling"].includes(section) ? "open" : ""}>
          <summary><span class="config-section-title"><strong>${escapeHtml(humanize(section))}</strong><small>${summary} groups and settings</small></span></summary>
          <div class="config-fields">${fields}</div>
        </details>
      `;
    }).join("");
  }



  const RULE_ACTION_TYPES = [
    { value: "none", label: "No action" },
    { value: "warn", label: "Warn" },
    { value: "timeout", label: "Timeout" },
    { value: "kick", label: "Kick" },
    { value: "ban", label: "Ban" },
  ];
  const RULE_SEVERITIES = [
    { key: "mild", label: "Mild", hint: "Minor / first-time violation" },
    { key: "moderate", label: "Moderate", hint: "Repeated or clearer violation" },
    { key: "high", label: "High", hint: "Serious violation" },
  ];

  function defaultRuleAction(type = "warn") {
    return { type, duration_minutes: type === "timeout" ? 60 : null };
  }
  function defaultRule(index = 0) {
    const n = index + 1;
    return { id: `rule-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`, title: `Rule ${n}`, description: "", enforcement: { mode: "single", action: defaultRuleAction("warn"), mild: defaultRuleAction("warn"), moderate: defaultRuleAction("timeout"), high: defaultRuleAction("ban") } };
  }
  function normalizeRuleAction(action) {
    const type = RULE_ACTION_TYPES.some((item) => item.value === action?.type) ? action.type : "none";
    const duration = type === "timeout" ? Math.max(1, Number(action?.duration_minutes) || 60) : null;
    return { type, duration_minutes: duration };
  }
  function normalizeRule(rule, index) {
    const enforcement = rule?.enforcement && typeof rule.enforcement === "object" ? rule.enforcement : {};
    const mode = enforcement.mode === "severity" ? "severity" : "single";
    return {
      id: String(rule?.id || `rule-${index + 1}`),
      title: String(rule?.title || `Rule ${index + 1}`),
      description: String(rule?.description || ""),
      enforcement: {
        mode,
        action: normalizeRuleAction(enforcement.action || { type: "warn" }),
        mild: normalizeRuleAction(enforcement.mild || { type: "warn" }),
        moderate: normalizeRuleAction(enforcement.moderate || { type: "timeout", duration_minutes: 60 }),
        high: normalizeRuleAction(enforcement.high || { type: "ban" }),
      },
    };
  }
  function markRulesDirty() {
    state.rulesDirty = true;
    const status = document.getElementById("rules-status");
    if (status) status.textContent = "Unsaved draft changes";
    renderRulesVersionStatus();
  }
  function renderRulesVersionStatus() {
    const published = document.getElementById("rules-version-published");
    const draft = document.getElementById("rules-version-draft");
    if (published) published.textContent = `v${Number(state.rules.version || 0)}${state.rules.published_at ? ` · ${formatDate(state.rules.published_at)}` : ""}`;
    if (draft) {
      if (state.rulesDirty) draft.textContent = "Unsaved draft changes";
      else if (state.rules.has_unpublished_changes) draft.textContent = `Draft v${Number(state.rules.draft_version || 0)} (unpublished changes)`;
      else draft.textContent = `Draft matches published${state.rules.draft_updated_at ? ` · ${formatDate(state.rules.draft_updated_at)}` : ""}`;
    }
  }
  async function ensureRulesChannelOptions() {
    const select = document.getElementById("rules-channel-select");
    if (!select) return;
    if (!state.configResources?.channels?.length) {
      try {
        const r = await api(`/api/resources?${guildQuery()}`);
        state.configResources = { roles: r.roles || [], channels: r.channels || [] };
      } catch {}
    }
    const channels = (state.configResources?.channels || []).filter((c) => !c.type || c.type === "text" || c.type === "news");
    const current = String(state.rules.rules_channel_id || "");
    select.innerHTML = `<option value="">Select a channel…</option>` + channels.map((c) => `<option value="${escapeHtml(c.id)}" ${String(c.id)===current?"selected":""}>#${escapeHtml(c.name)}</option>`).join("");
    if (current && !channels.some((c) => String(c.id) === current)) {
      const opt = document.createElement("option");
      opt.value = current; opt.textContent = `Channel ${current}`; opt.selected = true; select.appendChild(opt);
    }
  }
  function collectRulesFromDom() {
    const cards = Array.from(document.querySelectorAll(".rule-card[data-rule-id]"));
    const rules = cards.map((card, index) => {
      const id = card.dataset.ruleId;
      const title = card.querySelector("[data-field='title']").value.trim() || `Rule ${index + 1}`;
      const description = card.querySelector("[data-field='description']").value.trim();
      const mode = card.dataset.mode === "severity" ? "severity" : "single";
      const readAction = (scope) => {
        const type = card.querySelector(`[data-action-type='${scope}']`).value;
        const durationInput = card.querySelector(`[data-action-duration='${scope}']`);
        const duration = type === "timeout" ? Math.max(1, Number(durationInput?.value) || 60) : null;
        return { type, duration_minutes: duration };
      };
      return { id, title, description, enforcement: { mode, action: readAction("action"), mild: readAction("mild"), moderate: readAction("moderate"), high: readAction("high") } };
    });
    return {
      enabled: document.getElementById("rules-enabled").checked,
      show_enforcement: Boolean(state.rules.show_enforcement),
      review_channel_id: state.rules.review_channel_id || null,
      rules_channel_id: document.getElementById("rules-channel-select")?.value || state.rules.rules_channel_id || null,
      draft_rules: rules,
    };
  }
  function renderRuleActionFields(rule, scope, hint) {
    const action = normalizeRuleAction(rule.enforcement[scope] || {});
    const options = RULE_ACTION_TYPES.map((item) => `<option value="${item.value}" ${action.type === item.value ? "selected" : ""}>${escapeHtml(item.label)}</option>`).join("");
    const showDuration = action.type === "timeout";
    const severity = RULE_SEVERITIES.find((item) => item.key === scope);
    const tier = severity
      ? `<div class="rule-tier"><span class="severity-badge ${scope}">${severity.label}</span><small>${escapeHtml(hint)}</small></div>`
      : `<div class="rule-tier"><small>${escapeHtml(hint)}</small></div>`;
    const name = severity ? `${severity.label} action` : "Action";
    return `
      <div class="rule-action-row">
        ${tier}
        <label><span>Action</span><select data-action-type="${scope}" aria-label="${name}">${options}</select></label>
        <label ${showDuration ? "" : "hidden"}><span>Minutes</span><input data-action-duration="${scope}" type="number" min="1" max="40320" value="${escapeHtml(String(action.duration_minutes ?? 60))}" ${showDuration ? "" : "disabled"}></label>
      </div>`;
  }
  function renderRules() {
    const container = document.getElementById("rules-list");
    const rules = (state.rules.rules || []).map(normalizeRule);
    state.rules.rules = rules;
    document.getElementById("rules-enabled").checked = Boolean(state.rules.enabled);
    renderRulesVersionStatus();
    if (!rules.length) {
      container.innerHTML = `<div class="rule-empty">No draft rules yet. Add a rule, save draft, then publish when ready.</div>`;
      return;
    }
    container.innerHTML = rules.map((rule, index) => {
      const mode = rule.enforcement.mode === "severity" ? "severity" : "single";
      const single = renderRuleActionFields(rule, "action", "Applied whenever this rule is broken");
      const severity = RULE_SEVERITIES.map((item) => renderRuleActionFields(rule, item.key, item.hint)).join("");
      return `
        <article class="rule-card" data-rule-id="${escapeHtml(rule.id)}" data-mode="${mode}">
          <div class="rule-card-head">
            <span class="rule-index">${index + 1}</span>
            <input class="rule-title-input" data-field="title" type="text" maxlength="120" value="${escapeHtml(rule.title)}" placeholder="Rule title" aria-label="Rule ${index + 1} title">
            <button type="button" class="rule-remove" data-rule-remove="${escapeHtml(rule.id)}">Remove</button>
          </div>
          <div class="rule-card-body">
            <textarea class="rule-desc-input" data-field="description" maxlength="1000" placeholder="Describe the rule and any important context." aria-label="Rule ${index + 1} description">${escapeHtml(rule.description)}</textarea>
            <div class="rule-enforcement-head">
              <h3>Enforcement</h3>
              <div class="rule-mode-toggle" role="group" aria-label="Enforcement mode">
                <button type="button" data-rule-mode="single" class="${mode === "single" ? "active" : ""}" aria-pressed="${mode === "single"}">Single action</button>
                <button type="button" data-rule-mode="severity" class="${mode === "severity" ? "active" : ""}" aria-pressed="${mode === "severity"}">By severity</button>
              </div>
            </div>
            <div class="rule-tiers" data-rule-single ${mode === "single" ? "" : "hidden"}>${single}</div>
            <div class="rule-tiers" data-rule-severity ${mode === "severity" ? "" : "hidden"}>${severity}</div>
          </div>
        </article>`;
    }).join("");
    const status = document.getElementById("rules-status");
    if (status && !state.rulesDirty) status.textContent = `${rules.length} rule${rules.length === 1 ? "" : "s"} in draft`;
  }
  async function loadRules() {
    const result = await api("/api/rules");
    const mr = result.moderation_rules || {};
    state.rules = {
      enabled: Boolean(mr.enabled ?? true),
      show_enforcement: Boolean(mr.show_enforcement),
      review_channel_id: mr.review_channel_id || null,
      rules_channel_id: mr.rules_channel_id || null,
      version: Number(mr.version || 0),
      draft_version: Number(mr.draft_version || 0),
      published_at: mr.published_at || null,
      draft_updated_at: mr.draft_updated_at || null,
      has_unpublished_changes: Boolean(mr.has_unpublished_changes),
      published_rules: Array.isArray(mr.rules) ? mr.rules.map(normalizeRule) : [],
      rules: Array.isArray(mr.draft_rules) ? mr.draft_rules.map(normalizeRule) : [],
    };
    state.rulesDirty = false;
    renderRules();
    ensureRulesChannelOptions().catch(() => {});
  }
  async function saveRules() {
    const status = document.getElementById("rules-status");
    const button = document.getElementById("save-rules");
    const payload = { moderation_rules: collectRulesFromDom() };
    button.disabled = true;
    status.textContent = "Saving draft...";
    try {
      const result = await api("/api/rules", { method: "PUT", body: JSON.stringify(payload) });
      const mr = result.moderation_rules || {};
      state.rules.enabled = Boolean(mr.enabled);
      state.rules.show_enforcement = Boolean(mr.show_enforcement);
      state.rules.review_channel_id = mr.review_channel_id || null;
      state.rules.rules_channel_id = mr.rules_channel_id || null;
      state.rules.version = Number(mr.version || 0);
      state.rules.draft_version = Number(mr.draft_version || 0);
      state.rules.published_at = mr.published_at || null;
      state.rules.draft_updated_at = mr.draft_updated_at || null;
      state.rules.has_unpublished_changes = Boolean(mr.has_unpublished_changes);
      state.rules.published_rules = Array.isArray(mr.rules) ? mr.rules.map(normalizeRule) : [];
      state.rules.rules = Array.isArray(mr.draft_rules) ? mr.draft_rules.map(normalizeRule) : [];
      state.rulesDirty = false;
      renderRules();
      status.textContent = `Draft saved (${state.rules.rules.length} rule${state.rules.rules.length === 1 ? "" : "s"}).`;
      showToast("Rules draft saved.");
    } catch (error) {
      status.textContent = error.message;
      showToast(error.message, true);
    } finally {
      button.disabled = false;
    }
  }
  async function publishRules() {
    if (state.rulesDirty) {
      await saveRules();
      if (state.rulesDirty) return; // save failed
    }
    const status = document.getElementById("rules-status");
    const button = document.getElementById("publish-rules");
    const rulesChannel = document.getElementById("rules-channel-select")?.value || "";
    if (!window.confirm("Publish the current draft as the live rules? This will update /rules and replace the old published rules message in the selected rules channel (if configured).")) return;
    button.disabled = true;
    status.textContent = "Publishing rules...";
    try {
      const result = await api("/api/rules/publish", { method: "POST", body: JSON.stringify({ guild_id: currentGuild(), rules_channel_id: rulesChannel || null }) });
      const mr = result.moderation_rules || {};
      state.rules.version = Number(mr.version || 0);
      state.rules.draft_version = Number(mr.draft_version || 0);
      state.rules.published_at = mr.published_at || null;
      state.rules.draft_updated_at = mr.draft_updated_at || null;
      state.rules.has_unpublished_changes = Boolean(mr.has_unpublished_changes);
      state.rules.published_rules = Array.isArray(mr.rules) ? mr.rules.map(normalizeRule) : [];
      state.rules.rules = Array.isArray(mr.draft_rules) ? mr.draft_rules.map(normalizeRule) : state.rules.rules;
      state.rules.rules_channel_id = mr.rules_channel_id || rulesChannel || null;
      state.rulesDirty = false;
      renderRules();
      status.textContent = `Published v${state.rules.version}.`;
      showToast(`Rules published (v${state.rules.version}).`);
    } catch (error) {
      status.textContent = error.message;
      showToast(error.message, true);
    } finally {
      button.disabled = false;
    }
  }
  function addRule() {
    const current = collectRulesFromDom();
    state.rules.rules = current.draft_rules;
    state.rules.enabled = current.enabled;
    state.rules.rules_channel_id = current.rules_channel_id;
    state.rules.rules.push(defaultRule(state.rules.rules.length));
    state.rulesDirty = true;
    renderRules();
    markRulesDirty();
    const cards = document.querySelectorAll(".rule-card");
    cards[cards.length - 1]?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  async function loadConfig() {
    const status = document.getElementById("config-state");
    status.classList.remove("error", "dirty");
    const response = await api("/api/config");
    state.configDraft = JSON.parse(JSON.stringify(response.config));
    state.configRawMode = false;
    try {
      state.configResources = await api(`/api/resources?${guildQuery()}`);
    } catch (error) {
      state.configResources = { roles: [], channels: [] };
      status.textContent = `Discord role/channel pickers unavailable: ${error.message}`;
      status.classList.add("error");
    }
    renderConfigSections();
    document.getElementById("config-editor-panel").hidden = true;
    document.getElementById("config-sections").hidden = false;
    document.getElementById("config-raw-toggle").textContent = "Open advanced JSON editor ↗";
    document.getElementById("config-editor").value = JSON.stringify(state.configDraft, null, 2);
    document.getElementById("save-config").disabled = true;
    if (!status.classList.contains("error")) status.textContent = "All settings are up to date.";
    status.classList.remove("dirty");
  }

  function setNestedValue(target, path, value) {
    let cursor = target;
    for (const key of path.slice(0, -1)) cursor = cursor[key];
    cursor[path.at(-1)] = value;
  }

  function convertValue(value, type) {
    if (type !== "number") return value;
    const parsed = Number(value);
    if (!Number.isFinite(parsed)) throw new Error("Enter a valid number for every numeric setting.");
    // Discord IDs are too big for a JavaScript number; send them as text and the server converts them
    if (/^\d+$/.test(value) && !Number.isSafeInteger(parsed)) return value;
    return parsed;
  }

  function collectConfigForm() {
    const draft = JSON.parse(JSON.stringify(state.configDraft));
    for (const control of document.querySelectorAll("#config-sections [data-config-path]")) {
      const path = JSON.parse(control.dataset.configPath);
      const kind = control.dataset.configType;
      let value;
      if (kind === "boolean") value = control.checked;
      else if (kind === "json") {
        try { value = JSON.parse(control.value); }
        catch { throw new Error(`${humanize(path.at(-1))} isn't valid JSON.`); }
      } else if (control.dataset.valueType === "object" && control.value === "") value = null;
      else if (kind === "resource") value = convertValue(control.value, control.dataset.valueType);
      else if (kind === "resource-array") value = Array.from(control.selectedOptions, (option) => convertValue(option.value, control.dataset.valueType));
      else if (kind === "array") {
        value = control.value.split("\n").map((item) => item.trim()).filter(Boolean)
          .map((item) => convertValue(item, control.dataset.itemType));
      } else if (kind === "secret") {
        value = control.value.trim() === "" ? "[hidden]" : control.value;
      } else value = convertValue(control.value, control.dataset.valueType);
      setNestedValue(draft, path, value);
    }
    return draft;
  }

  function markConfigDirty() {
    const status = document.getElementById("config-state");
    status.textContent = "Unsaved changes";
    status.classList.remove("error");
    status.classList.add("dirty");
    document.getElementById("save-config").disabled = false;
  }

  async function saveConfig() {
    const status = document.getElementById("config-state");
    let config;
    try {
      config = state.configRawMode
        ? JSON.parse(document.getElementById("config-editor").value)
        : collectConfigForm();
    } catch (error) {
      status.textContent = error.message || "Configuration is invalid.";
      status.classList.add("error");
      showToast(error.message || "Configuration is invalid.", true);
      return;
    }
    status.textContent = "Saving changes…";
    status.classList.remove("dirty", "error");
    document.getElementById("save-config").disabled = true;
    try {
      const result = await api("/api/config", { method: "PUT", body: JSON.stringify({ config }) });
      showToast("Settings saved. Restart BotKisser to apply them.");
      status.textContent = result.restart_required ? "Saved · restart BotKisser to apply changes." : "Saved.";
      await loadConfig();
    } catch (error) {
      status.textContent = error.message;
      status.classList.add("error");
      showToast(error.message, true);
      document.getElementById("save-config").disabled = false;
    }
  }

  function toggleRawConfig() {
    const panel = document.getElementById("config-editor-panel");
    const sections = document.getElementById("config-sections");
    const button = document.getElementById("config-raw-toggle");
    if (!state.configRawMode) {
      try {
        document.getElementById("config-editor").value = JSON.stringify(collectConfigForm(), null, 2);
      } catch (error) {
        showToast(error.message || "Settings contain an invalid value.", true);
        return;
      }
      state.configRawMode = true;
      panel.hidden = false;
      sections.hidden = true;
      button.textContent = "Back to settings form";
    } else {
      try {
        state.configDraft = JSON.parse(document.getElementById("config-editor").value);
      } catch {
        showToast("Fix the JSON before returning to the settings form.", true);
        return;
      }
      state.configRawMode = false;
      renderConfigSections();
      panel.hidden = true;
      sections.hidden = false;
      button.textContent = "Open advanced JSON editor ↗";
      markConfigDirty();
    }
  }

  function filterConfigSections() {
    const query = document.getElementById("config-search").value.trim().toLowerCase();
    for (const section of document.querySelectorAll(".config-section")) {
      section.hidden = Boolean(query) && !section.textContent.toLowerCase().includes(query);
    }
  }

  function focusMemberSearch() {
    switchPage("members");
    window.setTimeout(() => document.getElementById("member-query").focus(), 0);
  }

  function okToReload() {
    const page = document.querySelector(".page.active")?.id.replace("page-", "");
    const unsaved = (page === "config" && document.getElementById("config-state").classList.contains("dirty"))
      || (page === "rules" && state.rulesDirty);
    return !unsaved || window.confirm("Discard your unsaved changes and reload?");
  }

  document.querySelectorAll("[data-page]").forEach((button) => {
    button.addEventListener("click", () => switchPage(button.dataset.page));
  });
  document.querySelectorAll("[data-refresh]").forEach((button) => {
    button.addEventListener("click", () => okToReload() && loadPage(button.dataset.refresh));
  });

  guildSelect.addEventListener("change", () => {
    updateGuildBrand();
    state.selectedMember = null;
    state.analyticsOffset = 0;
    state.levelingOffset = 0;
    resetEventCursor();
    loadPage(document.querySelector(".page.active")?.id.replace("page-", "") || "overview");
  });
  document.getElementById("refresh-page").addEventListener("click", () => {
    if (!okToReload()) return;
    loadPage(document.querySelector(".page.active")?.id.replace("page-", "") || "overview");
  });
  document.getElementById("quick-action-open").addEventListener("click", () => openActionDialog());
  document.querySelectorAll("[data-open-action]").forEach((button) => button.addEventListener("click", () => openActionDialog()));
  document.getElementById("shortcut-member-search").addEventListener("click", focusMemberSearch);
  document.getElementById("mobile-nav-toggle").addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("open");
    document.getElementById("sidebar-backdrop")?.classList.toggle("open");
  });
  document.getElementById("sidebar-backdrop")?.addEventListener("click", () => {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop").classList.remove("open");
  });
  document.getElementById("member-query").addEventListener("input", (event) => {
    window.clearTimeout(memberSearchTimer);
    memberSearchTimer = window.setTimeout(() => loadMembers(event.target.value).catch((error) => showPageError(error.message)), 260);
  });
  document.getElementById("member-filter").addEventListener("change", renderMemberCards);
  document.getElementById("members-grid").addEventListener("click", (event) => {
    const card = event.target.closest("[data-open-member]");
    if (!card) return;
    state.selectedMember = state.membersById.get(String(card.dataset.openMember));
    renderMemberCards();
    renderMemberDetail();
  });
  document.getElementById("member-detail").addEventListener("click", (event) => {
    const action = event.target.closest("[data-member-action]");
    const removeRole = event.target.closest("[data-role-remove]");
    const copyButton = event.target.closest("[data-copy-id]");
    if (action && state.selectedMember) openActionDialog(state.selectedMember, action.dataset.memberAction);
    if (removeRole && state.selectedMember) updateRole(state.selectedMember, removeRole.dataset.roleRemove, "remove");
    if (copyButton) copyToClipboard(copyButton.dataset.copyId, "Discord ID copied.");
    if (event.target.closest("#role-add-button") && state.selectedMember) {
      const roleId = document.getElementById("role-add-select").value;
      if (roleId) updateRole(state.selectedMember, roleId, "add");
    }
  });

  const actionDialog = document.getElementById("action-dialog");
  document.getElementById("action-close").addEventListener("click", () => actionDialog.close());
  document.getElementById("action-cancel").addEventListener("click", () => actionDialog.close());
  document.getElementById("member-action-form").addEventListener("submit", submitMemberAction);
  document.getElementById("action-type").addEventListener("change", () => {
    updateActionDialogFields();
    document.getElementById("action-member-results").replaceChildren();
    if (document.getElementById("action-member-query").value.trim()) searchMembersForAction(document.getElementById("action-member-query").value);
  });
  document.getElementById("action-member-query").addEventListener("input", (event) => {
    window.clearTimeout(actionSearchTimer);
    actionSearchTimer = window.setTimeout(() => searchMembersForAction(event.target.value), 240);
  });
  document.getElementById("action-member-results").addEventListener("click", (event) => {
    const button = event.target.closest("[data-action-member]");
    if (!button) return;
    const id = button.dataset.actionMember;
    const member = state.membersById.get(String(id))
      || state.bans.find((user) => String(user.id) === String(id));
    if (member) setActionTarget({ ...member, display_name: member.display_name || member.name });
  });
  document.getElementById("action-selected-member").addEventListener("click", (event) => {
    if (event.target.closest("[data-clear-action-member]")) setActionTarget(null);
  });
  document.getElementById("bans-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-unban-id]");
    if (!button) return;
    openActionDialog({ id: button.dataset.unbanId, name: button.dataset.unbanName, display_name: button.dataset.unbanName, banned: true }, "unban");
  });
  document.getElementById("load-bans").addEventListener("click", () => loadBans().catch((error) => showToast(error.message, true)));
  document.getElementById("close-bans").addEventListener("click", () => { document.getElementById("bans-panel").hidden = true; });
  document.getElementById("moderation-search").addEventListener("input", renderCases);
  document.getElementById("moderation-filter").addEventListener("change", renderCases);

  document.querySelectorAll("[data-ticket-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      state.ticketFilter = button.dataset.ticketFilter;
      renderTickets();
    });
  });
  document.getElementById("ticket-search").addEventListener("input", renderTickets);
  document.getElementById("ticket-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-close-ticket]");
    if (!button) return;
    confirmTicketClose({
      ticketId: button.dataset.closeTicket,
      owner: button.dataset.closeOwner,
      channel: button.dataset.closeChannel,
    });
  });
  document.getElementById("ticket-close-confirm").addEventListener("change", (event) => {
    document.getElementById("ticket-confirm").disabled = !event.target.checked;
  });
  document.getElementById("ticket-close-form").addEventListener("submit", submitTicketClose);
  document.getElementById("ticket-cancel").addEventListener("click", () => document.getElementById("ticket-dialog").close());
  document.getElementById("ticket-close-x").addEventListener("click", () => document.getElementById("ticket-dialog").close());

  document.getElementById("analytics-dataset").addEventListener("change", () => {
    state.analyticsOffset = 0;
    loadAnalyticsDetails().catch((error) => showPageError(error.message));
  });
  document.getElementById("analytics-search").addEventListener("input", () => {
    window.clearTimeout(analyticsSearchTimer);
    analyticsSearchTimer = window.setTimeout(() => {
      state.analyticsOffset = 0;
      loadAnalyticsDetails().catch((error) => showPageError(error.message));
    }, 250);
  });
  document.getElementById("analytics-prev").addEventListener("click", () => {
    const offset = Math.max(0, state.analyticsOffset - 100);
    loadAnalyticsDetails(offset).catch((error) => showPageError(error.message));
  });
  document.getElementById("analytics-next").addEventListener("click", () => {
    loadAnalyticsDetails(state.analyticsOffset + 100).catch((error) => showPageError(error.message));
  });

  document.getElementById("event-search").addEventListener("input", () => {
    window.clearTimeout(eventSearchTimer);
    eventSearchTimer = window.setTimeout(() => {
      resetEventCursor();
      loadEvents().catch((error) => showPageError(error.message));
    }, 280);
  });
  document.getElementById("event-type").addEventListener("change", () => {
    resetEventCursor();
    loadEvents().catch((error) => showPageError(error.message));
  });
  document.getElementById("winter-progress-search").addEventListener("input", renderWinterProgress);
  document.getElementById("debrief-progress-search").addEventListener("input", renderDebriefProgress);
  document.getElementById("debrief-preview-search").addEventListener("input", renderDebriefPreview);
  document.getElementById("event-scope").addEventListener("change", () => {
    resetEventCursor();
    loadEvents().catch((error) => showPageError(error.message));
  });
  document.getElementById("event-next").addEventListener("click", () => {
    if (!state.eventNextBefore) return;
    state.eventPrevious.push(state.eventBefore);
    state.eventBefore = state.eventNextBefore;
    loadEvents().catch((error) => showPageError(error.message));
  });
  document.getElementById("event-prev").addEventListener("click", () => {
    if (!state.eventPrevious.length) return;
    state.eventBefore = state.eventPrevious.pop();
    loadEvents().catch((error) => showPageError(error.message));
  });

  document.getElementById("sticky-form").addEventListener("submit", submitSticky);
  document.getElementById("sticky-cancel-edit").addEventListener("click", resetStickyEditor);
  document.getElementById("sticky-list").addEventListener("click", async (event) => {
    const edit = event.target.closest("[data-edit-sticky]");
    const remove = event.target.closest("[data-remove-sticky]");
    if (edit) {
      const sticky = state.stickies.find((row) => row.channel_id === edit.dataset.editSticky);
      if (!sticky) return;
      const channelSelect = document.getElementById("sticky-channel");
      if (Array.from(channelSelect.options).some((option) => option.value === sticky.channel_id)) channelSelect.value = sticky.channel_id;
      document.getElementById("sticky-content").value = sticky.content;
      document.getElementById("sticky-form").dataset.editingChannel = sticky.channel_id;
      document.getElementById("sticky-editor-title").textContent = `Edit sticky in #${sticky.channel_name}`;
      document.getElementById("sticky-editing-label").textContent = `Editing #${sticky.channel_name}`;
      document.getElementById("sticky-save").textContent = "Save changes";
      document.getElementById("sticky-cancel-edit").hidden = false;
      document.getElementById("sticky-content").focus();
    } else if (remove) {
      const sticky = state.stickies.find((row) => row.channel_id === remove.dataset.removeSticky);
      if (!sticky || !window.confirm(`Remove the sticky message from #${sticky.channel_name}? The bot’s pinned sticky message will also be deleted.`)) return;
      remove.disabled = true;
      try {
        await api(`/api/stickies/${encodeURIComponent(sticky.channel_id)}`, {
          method: "DELETE",
          body: JSON.stringify({ guild_id: currentGuild() }),
        });
        showToast(`Sticky removed from #${sticky.channel_name}.`);
        await loadStickies();
      } catch (error) {
        showToast(error.message, true);
      } finally {
        remove.disabled = false;
      }
    }
  });

  document.getElementById("fireboard-list").addEventListener("click", (event) => {
    const remove = event.target.closest("[data-remove-fire]");
    if (remove) removeFireboardEntry(remove.dataset.removeFire);
  });

  document.getElementById("leveling-search").addEventListener("input", () => {
    window.clearTimeout(levelingSearchTimer);
    levelingSearchTimer = window.setTimeout(() => loadLeveling(0).catch((error) => showPageError(error.message)), 260);
  });
  document.getElementById("leveling-prev").addEventListener("click", () => {
    loadLeveling(Math.max(0, state.levelingOffset - 100)).catch((error) => showPageError(error.message));
  });
  document.getElementById("leveling-next").addEventListener("click", () => {
    loadLeveling(state.levelingOffset + 100).catch((error) => showPageError(error.message));
  });
  document.getElementById("leveling-table").addEventListener("click", (event) => {
    const button = event.target.closest("[data-edit-level]");
    if (button) openLevelingDialog(button.dataset.editLevel, button.dataset.memberName);
  });
  document.getElementById("leveling-form").addEventListener("submit", submitLeveling);
  document.getElementById("leveling-action").addEventListener("change", updateLevelingFields);
  document.getElementById("leveling-close").addEventListener("click", () => document.getElementById("leveling-dialog").close());
  document.getElementById("leveling-cancel").addEventListener("click", () => document.getElementById("leveling-dialog").close());

  document.getElementById("command-search").addEventListener("input", renderCommands);

  document.querySelectorAll("[data-uc-tab]").forEach((tab) => tab.addEventListener("click", () => {
    document.querySelectorAll("[data-uc-tab]").forEach((other) => {
      other.setAttribute("aria-pressed", String(other === tab));
      document.getElementById(other.dataset.ucTab).hidden = other !== tab;
    });
  }));
  document.getElementById("usercheckup-id").addEventListener("keydown", (event) => {
    if (event.key === "Enter") document.getElementById("usercheckup-load").click();
  });
  document.getElementById("usercheckup-load").addEventListener("click", () => {
    const id = document.getElementById("usercheckup-id").value.trim();
    if (!id) return showToast("Enter a user ID.", "error");
    loadUserCheckupDetails(id).catch((e) => showToast(e.message, "error"));
  });
  let ucTimer;
  document.getElementById("usercheckup-query").addEventListener("input", () => {
    window.clearTimeout(ucTimer);
    ucTimer = window.setTimeout(() => loadUserCheckup().catch((error) => showPageError(error.message)), 260);
  });
  document.getElementById("usercheckup-member-list").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-usercheckup-pick]");
    if (!btn) return;
    document.getElementById("usercheckup-id").value = btn.dataset.usercheckupPick;
    loadUserCheckupDetails(btn.dataset.usercheckupPick).catch((e) => showToast(e.message, "error"));
  });

  document.getElementById("logs-search").addEventListener("input", renderLogs);
  document.getElementById("logs-level").addEventListener("change", renderLogs);
  document.getElementById("logs-auto-refresh").addEventListener("change", updateLogRefresh);
  document.getElementById("copy-logs").addEventListener("click", () => {
    const visible = Array.from(document.querySelectorAll("#log-output .log-message"), (node) => node.textContent);
    copyToClipboard(visible.join("\n"), `${visible.length} visible log lines copied.`);
  });


  document.getElementById("add-rule")?.addEventListener("click", addRule);
  document.getElementById("add-rule-bottom")?.addEventListener("click", addRule);
  document.getElementById("save-rules")?.addEventListener("click", () => saveRules().catch((error) => showToast(error.message, true)));
  document.getElementById("publish-rules")?.addEventListener("click", () => publishRules().catch((error) => showToast(error.message, true)));
  document.getElementById("rules-enabled")?.addEventListener("change", () => {
    state.rules.enabled = document.getElementById("rules-enabled").checked;
    markRulesDirty();
  });
  document.getElementById("rules-channel-select")?.addEventListener("change", () => {
    state.rules.rules_channel_id = document.getElementById("rules-channel-select").value || null;
    markRulesDirty();
  });
  document.getElementById("rules-list")?.addEventListener("click", (event) => {
    const remove = event.target.closest("[data-rule-remove]");
    if (remove) {
      const current = collectRulesFromDom();
      state.rules.rules = current.draft_rules.filter((rule) => rule.id !== remove.dataset.ruleRemove);
      state.rules.enabled = current.enabled;
      state.rules.rules_channel_id = current.rules_channel_id;
      state.rulesDirty = true;
      renderRules();
      markRulesDirty();
      return;
    }
    const modeBtn = event.target.closest("[data-rule-mode]");
    if (modeBtn) {
      const card = modeBtn.closest(".rule-card");
      if (!card) return;
      card.dataset.mode = modeBtn.dataset.ruleMode;
      card.querySelectorAll("[data-rule-mode]").forEach((btn) => btn.classList.toggle("active", btn === modeBtn));
      card.querySelectorAll("[data-rule-mode]").forEach((btn) => btn.setAttribute("aria-pressed", String(btn === modeBtn)));
      card.querySelector("[data-rule-single]").hidden = card.dataset.mode !== "single";
      card.querySelector("[data-rule-severity]").hidden = card.dataset.mode !== "severity";
      markRulesDirty();
    }
  });
  document.getElementById("rules-list")?.addEventListener("input", (event) => {
    if (event.target.matches("input, textarea, select")) markRulesDirty();
  });
  document.getElementById("rules-list")?.addEventListener("change", (event) => {
    const typeSelect = event.target.closest("[data-action-type]");
    if (typeSelect) {
      const scope = typeSelect.dataset.actionType;
      const card = typeSelect.closest(".rule-card");
      const duration = card?.querySelector(`[data-action-duration='${scope}']`);
      const wrap = duration?.closest("label");
      const show = typeSelect.value === "timeout";
      if (wrap) wrap.hidden = !show;
      if (duration) {
        duration.disabled = !show;
        if (show && !duration.value) duration.value = "60";
      }
    }
    if (event.target.matches("input, textarea, select")) markRulesDirty();
  });
  document.getElementById("config-sections").addEventListener("input", (event) => {
    if (event.target.matches("[data-config-path]")) markConfigDirty();
  });
  document.getElementById("config-sections").addEventListener("change", (event) => {
    if (event.target.matches("[data-config-path]")) markConfigDirty();
  });
  document.getElementById("config-sections").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-secret-toggle]");
    if (!btn) return;
    const input = document.getElementById(btn.dataset.secretToggle);
    if (!input) return;
    const showing = input.type === "text";
    input.type = showing ? "password" : "text";
    btn.textContent = showing ? "Show" : "Hide";
  });
  document.getElementById("config-search").addEventListener("input", filterConfigSections);
  document.getElementById("save-config").addEventListener("click", saveConfig);
  document.getElementById("config-raw-toggle").addEventListener("click", toggleRawConfig);
  document.getElementById("config-editor").addEventListener("input", markConfigDirty);

  document.getElementById("db-select")?.addEventListener("change", () => { state.dbOffset=0; loadDbTables(); });
  document.getElementById("db-load")?.addEventListener("click", () => { state.dbOffset=0; loadDbRows(); });
  document.getElementById("db-prev")?.addEventListener("click", () => { state.dbOffset = Math.max(0, state.dbOffset - state.dbLimit); loadDbRows(); });
  document.getElementById("db-next")?.addEventListener("click", () => { if (state.dbOffset + state.dbLimit < state.dbTotal) { state.dbOffset += state.dbLimit; loadDbRows(); } });

  async function pollSiteDeploy() {
    for (let i = 0; i < 360; i++) { // deploys can take up to 30 minutes
      await new Promise((r) => setTimeout(r, 5000));
      if (!pageIsActive("site")) break;
      await refreshSiteStatus();
      if (!state.siteStatus?.deploy?.running) break;
    }
  }

  document.getElementById("site-deploy-run")?.addEventListener("click", async () => {
    const status = document.getElementById("site-deploy-status");
    const btn = document.getElementById("site-deploy-run");
    btn.disabled = true;
    status.textContent = "Starting deploy…";
    try {
      await api("/api/site/deploy", { method: "POST", body: "{}" });
      showToast("Site deploy started.");
      await refreshSiteStatus();
      await pollSiteDeploy();
    } catch (error) {
      status.textContent = error.message;
      showToast(error.message, true);
      btn.disabled = false;
    }
  });

  document.getElementById("site-sync-run")?.addEventListener("click", async () => {
    const btn = document.getElementById("site-sync-run");
    btn.disabled = true;
    try {
      await saveSiteContent();
      const res = await api("/api/site/sync", { method: "POST", body: "{}" });
      state.siteGenerated = res.generated || state.siteGenerated;
      showToast("Live data synced.");
      await loadSite();
    } catch (error) {
      showToast(error.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("site-save-run")?.addEventListener("click", async () => {
    const btn = document.getElementById("site-save-run");
    btn.disabled = true;
    try {
      await saveSiteContent();
    } catch (error) {
      showToast(error.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("site-publish-run")?.addEventListener("click", async () => {
    const btn = document.getElementById("site-publish-run");
    const status = document.getElementById("site-deploy-status");
    btn.disabled = true;
    status.textContent = "Syncing and starting deploy…";
    try {
      await saveSiteContent();
      const res = await api("/api/site/publish", { method: "POST", body: "{}" });
      state.siteGenerated = res.generated || state.siteGenerated;
      showToast("Site publish started (sync + deploy).");
      await loadSite();
      await pollSiteDeploy();
    } catch (error) {
      status.textContent = error.message;
      showToast(error.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("site-section-list")?.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-site-section]");
    if (!btn) return;
    try { collectSiteEditor(); } catch (error) { showToast(error.message, true); return; }
    state.siteSection = btn.dataset.siteSection;
    renderSiteEditor();
  });

  document.getElementById("site-section-editor")?.addEventListener("click", (event) => {
    const add = event.target.closest("[data-site-add]");
    const remove = event.target.closest("[data-site-remove]");
    const move = event.target.closest("[data-site-move]");
    const apply = event.target.closest("#site-raw-apply");
    if (apply) {
      try {
        state.siteContent = JSON.parse(document.getElementById("site-raw-json").value);
        showToast("JSON applied.");
        renderSiteEditor();
      } catch (error) {
        showToast("Invalid JSON: " + error.message, true);
      }
      return;
    }
    if (add) {
      collectSiteEditor();
      const path = add.dataset.siteAdd;
      const arr = getByPath(state.siteContent, path);
      const next = Array.isArray(arr) ? arr.slice() : [];
      if (path.endsWith("stats")) next.push({ label: "", value: "" });
      else if (path.endsWith("testimonials.items")) next.push({ userId: "", name: "", memberSince: "", quote: "", image: "" });
      else if (path.endsWith("rules.items")) next.push({ title: "", description: "" });
      else if (path.endsWith("features.cards")) next.push({ title: "", description: "", tags: [] });
      else next.push({ title: "", description: "" });
      setByPath(state.siteContent, path, next);
      renderSiteEditor();
    }
    if (move) {
      collectSiteEditor();
      const [path, idxStr, dir] = move.dataset.siteMove.split(":");
      const idx = Number(idxStr);
      const arr = getByPath(state.siteContent, path);
      if (Array.isArray(arr)) {
        const j = dir === "up" ? idx - 1 : idx + 1;
        if (j >= 0 && j < arr.length) {
          [arr[idx], arr[j]] = [arr[j], arr[idx]];
          setByPath(state.siteContent, path, arr);
          renderSiteEditor();
        }
      }
    }
    if (remove) {
      collectSiteEditor();
      const [path, idxStr] = remove.dataset.siteRemove.split(":");
      const idx = Number(idxStr);
      const arr = getByPath(state.siteContent, path);
      if (Array.isArray(arr)) {
        arr.splice(idx, 1);
        setByPath(state.siteContent, path, arr);
        renderSiteEditor();
      }
    }
  });

  document.getElementById("run-maintenance-cleanup")?.addEventListener("click", async () => {
    const status = document.getElementById("maintenance-status");
    const btn = document.getElementById("run-maintenance-cleanup");
    btn.disabled = true; status.textContent = "Running cleanup/archive…";
    try {
      const r = await api("/api/maintenance/cleanup", { method: "POST", body: JSON.stringify({}) });
      status.textContent = `Done. warnings=${r.warning_duplicates_removed} modlogs=${r.modlog_duplicates_removed} analytics_archived_removed=${r.analytics_archived_removed}`;
      showToast("Cleanup/archive finished.");
    } catch (e) { status.textContent = e.message; showToast(e.message, true); }
    finally { btn.disabled = false; }
  });

  document.getElementById("debrief-render-run")?.addEventListener("click", async () => {
    const status = document.getElementById("debrief-render-status");
    const btn = document.getElementById("debrief-render-run");
    btn.disabled = true;
    status.textContent = "Starting render…";
    try {
      const yearVal = document.getElementById("debrief-render-year").value;
      const rescanVal = document.getElementById("debrief-render-rescan").value;
      const body = {
        render_only: document.getElementById("debrief-render-only").checked,
        deploy_site: document.getElementById("debrief-render-deploy").checked,
        publish: true,
      };
      if (yearVal) body.year = Number(yearVal);
      if (rescanVal !== "") body.rescan_days = Number(rescanVal);
      const result = await api("/api/debrief/render", { method: "POST", body: JSON.stringify(body) });
      status.textContent = result.started ? "Render started. Check bot logs for progress." : "No render started.";
      showToast("Debrief render started.");
    } catch (error) {
      status.textContent = error.message;
      showToast(error.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  document.addEventListener("keydown", (event) => {
    const isTyping = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName);
    if (event.ctrlKey || event.metaKey || event.altKey || document.querySelector("dialog[open]")) return;
    if (!isTyping && event.key.toLowerCase() === "q") {
      event.preventDefault();
      openActionDialog();
    } else if (!isTyping && event.key === "/") {
      event.preventDefault();
      if (pageIsActive("members")) document.getElementById("member-query").focus();
      else if (pageIsActive("logs")) document.getElementById("logs-search").focus();
      else if (pageIsActive("events")) document.getElementById("event-search").focus();
      else if (pageIsActive("analytics")) document.getElementById("analytics-search").focus();
      else focusMemberSearch();
    }
  });

  async function copyToClipboard(value, successMessage) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("Clipboard access is unavailable in this browser context.");
      await navigator.clipboard.writeText(value);
      showToast(successMessage);
    } catch (error) {
      showToast(error.message || "Could not copy to clipboard.", true);
    }
  }

  const editsForms = (event) => {
    if (event.type !== "click" || event.target.closest("[data-form-add-q], [data-form-del], [data-q-del], #forms-add-form")) formsDirty = true;
  };
  const editsSite = (event) => {
    if (event.type !== "click" || event.target.closest("[data-site-add], [data-site-remove], [data-site-move], #site-raw-apply")) siteDirty = true;
  };
  for (const type of ["input", "change", "click"]) {
    // capture phase: these buttons redraw the editor, which detaches them before the event bubbles up
    document.getElementById("forms-editor")?.addEventListener(type, editsForms, true);
    document.getElementById("site-section-editor")?.addEventListener(type, editsSite, true);
  }
  window.addEventListener("beforeunload", (event) => {
    const settings = document.getElementById("config-state").classList.contains("dirty");
    if (formsDirty || siteDirty || settings || state.rulesDirty) event.preventDefault();
  });

  async function boot() {
    try {
      await loadGuilds();
    } catch (error) {
      showPageError(error.message);
    }
    await loadOverview().catch((error) => showPageError(error.message));
    updateLogRefresh();
  }

  boot();
})();

const loginForm = document.getElementById("loginForm");
const loginBtn = document.getElementById("loginBtn");
const message = document.getElementById("message");
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");
const dashboard = document.getElementById("dashboard");
const loginSection = document.getElementById("loginSection");
const attendanceList = document.getElementById("attendanceList");
const searchInput = document.getElementById("searchInput");
const searchEmpty = document.getElementById("searchEmpty");

loginForm.addEventListener("submit", async event => {
    event.preventDefault();
    message.textContent = "";
    message.classList.remove("error-message");

    if (!usernameInput.value.trim()) {
        message.textContent = "Enter your college username.";
        message.classList.add("error-message");
        usernameInput.focus();
        return;
    }

    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 90000);

    loginBtn.disabled = true;
    loginBtn.textContent = "Connecting to college portal...";
    message.textContent = "Signing in and loading your attendance. This can take a few seconds.";

    try {
        const response = await fetch("/api/attendance", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                username: usernameInput.value.trim(),
                password: passwordInput.value
            }),
            signal: controller.signal
        });

        let result;
        try {
            result = await response.json();
        } catch {
            throw new Error("The attendance service returned an unreadable response. Restart the app and try again.");
        }

        if (!response.ok) {
            throw new Error(getErrorMessage(result.detail));
        }

        if (!Array.isArray(result.subjects) || result.subjects.length === 0) {
            throw new Error("The college portal returned no attendance records. Check the attendance page directly.");
        }
        if (!result.analytics || result.subjects.some(item => !item.analytics)) {
            throw new Error("Attendance insights are missing. Restart AttendX and sign in again.");
        }

        showDashboard(result);
        loginSection.hidden = true;
        dashboard.hidden = false;
        message.textContent = "";
    } catch (error) {
        message.classList.add("error-message");
        if (error.name === "AbortError") {
            message.textContent = "The request timed out. Check your connection and try again.";
        } else if (error instanceof TypeError) {
            message.textContent = "Could not reach the attendance app. Make sure its server is running, then retry.";
        } else {
            message.textContent = error.message;
        }
        passwordInput.value = "";
    } finally {
        window.clearTimeout(timeout);
        loginBtn.disabled = false;
        loginBtn.textContent = "Sign in and view attendance";
        if (!dashboard.hidden) {
            passwordInput.value = "";
        }
    }
});

function getErrorMessage(detail) {
    if (typeof detail === "string" && detail) {
        return detail;
    }

    if (Array.isArray(detail)) {
        const messages = detail.map(item => {
            const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
            if (field === "username") return "Enter a valid college username (maximum 128 characters).";
            if (field === "password") return "Enter a valid college password (maximum 256 characters).";
            return item.msg || "";
        }).filter(Boolean);

        if (messages.length) {
            return messages.join(" ");
        }
    }

    return "Unable to fetch attendance. Please try again.";
}

function showDashboard(data) {
    const analytics = data.analytics;
    const hasPeriods = data.total_held > 0;
    const overallCard = document.getElementById("overallCard");
    const safeSkipCard = document.getElementById("safeSkipCard");
    const recoveryCard = document.getElementById("recoveryCard");
    const statusCard = document.getElementById("statusCard");
    const statusLabel = getStatusLabel(analytics.status);

    document.getElementById("overall").textContent = hasPeriods
        ? `${Number(analytics.percentage).toFixed(2)}%`
        : "—";
    document.getElementById("overallDetail").textContent = hasPeriods
        ? `${data.total_attended} of ${data.total_held} periods attended across ${data.total_subjects} subjects.`
        : "No periods recorded yet.";
    document.getElementById("overallStatus").textContent = statusLabel;
    overallCard.dataset.status = analytics.status;

    const safeSkip = analytics.safe_skip_periods;
    document.getElementById("safeSkipPeriods").textContent = safeSkip === null
        ? "—"
        : String(safeSkip);
    document.getElementById("safeSkipDetail").textContent =
        analytics.status === "no_data"
            ? "Available after periods are recorded."
            : safeSkip === 0
                ? "No periods can be skipped while staying at or above 75%."
                : `${safeSkip} periods across your schedule while keeping overall attendance at 75%; check each subject before skipping.`;
    safeSkipCard.dataset.status = analytics.status;

    const recoveryPeriods = analytics.recovery_periods;
    document.getElementById("recoveryPeriods").textContent = recoveryPeriods === null
        ? "—"
        : String(recoveryPeriods);
    document.getElementById("recoveryDetail").textContent =
        analytics.status === "shortage"
            ? `Attend ${recoveryPeriods} consecutive periods; projected attendance ${Number(analytics.projected_percentage).toFixed(2)}%.`
            : analytics.status === "safe"
                ? "No recovery needed; attendance meets the 75% target."
                : "Available after periods are recorded.";
    recoveryCard.dataset.status = analytics.status;

    document.getElementById("attendanceStatus").textContent = statusLabel;
    document.getElementById("attendanceStatusDetail").textContent =
        analytics.status === "safe"
            ? "Current attendance is at or above the 75% requirement."
            : analytics.status === "shortage"
                ? "Attend upcoming periods to recover; avoid missing more."
                : "Attendance status is unavailable until periods are recorded.";
    statusCard.dataset.status = analytics.status;

    const overallProgress = document.querySelector("#overallProgress .progress-fill");
    const overallPercentage = hasPeriods ? Number(analytics.percentage) : 0;
    overallProgress.style.width = `${Math.max(0, Math.min(100, overallPercentage))}%`;
    overallProgress.className = `progress-fill ${analytics.status === "no_data" ? "neutral" : analytics.status === "safe" ? "good" : "low"}`;
    document.getElementById("overallProgress").setAttribute(
        "aria-valuenow",
        String(overallPercentage)
    );

    displaySubjects(data.subjects);
}

function getStatusLabel(status) {
    if (status === "safe") return "Safe";
    if (status === "shortage") return "Attendance shortage";
    return "No periods yet";
}

function displaySubjects(subjects) {
    attendanceList.replaceChildren();

    subjects.forEach(item => {
        const analytics = item.analytics;
        const percentage = analytics.percentage === null ? 0 : Number(analytics.percentage);
        const held = Number(item.held);
        const attended = Number(item.attended);
        const safePercentage = Math.max(0, Math.min(100, percentage));
        const hasClasses = held > 0;
        const isOnTrack = analytics.status === "safe";
        const card = document.createElement("article");
        card.className = "subject-card";
        card.dataset.status = analytics.status;

        const heading = document.createElement("div");
        heading.className = "subject-heading";

        const title = document.createElement("h3");
        title.textContent = item.subject;

        const badge = document.createElement("span");
        badge.className = `attendance-badge ${analytics.status === "no_data" ? "neutral" : isOnTrack ? "good" : "low"}`;
        badge.textContent = getStatusLabel(analytics.status);
        heading.append(title, badge);

        const scoreRow = document.createElement("div");
        scoreRow.className = "score-row";

        const score = document.createElement("strong");
        score.className = "percentage";
        score.textContent = hasClasses ? `${percentage.toFixed(2)}%` : "—";

        const count = document.createElement("span");
        count.className = "class-count";
        count.textContent = hasClasses
            ? `${attended} of ${held} periods attended`
            : "No classes held yet";
        scoreRow.append(score, count);

        const progress = document.createElement("div");
        progress.className = "progress";
        progress.setAttribute("role", "progressbar");
        progress.setAttribute("aria-label", `${item.subject} attendance`);
        progress.setAttribute("aria-valuemin", "0");
        progress.setAttribute("aria-valuemax", "100");
        progress.setAttribute("aria-valuenow", safePercentage.toFixed(2));

        const fill = document.createElement("div");
        fill.className = `progress-fill ${analytics.status === "no_data" ? "neutral" : isOnTrack ? "good" : "low"}`;
        fill.style.width = `${safePercentage}%`;
        progress.append(fill);

        card.append(heading, scoreRow, progress);
        attendanceList.append(card);
    });

    updateSearch();
}

function updateSearch() {
    const query = searchInput.value.trim().toLocaleLowerCase();
    let visibleCount = 0;

    document.querySelectorAll(".subject-card").forEach(card => {
        const matches = card.querySelector("h3").textContent.toLocaleLowerCase().includes(query);
        card.hidden = !matches;
        if (matches) visibleCount += 1;
    });

    searchEmpty.hidden = visibleCount > 0;
}

searchInput.addEventListener("input", updateSearch);

document.getElementById("newLoginBtn").addEventListener("click", () => {
    dashboard.hidden = true;
    loginSection.hidden = false;
    passwordInput.value = "";
    usernameInput.focus();
    searchInput.value = "";
    attendanceList.replaceChildren();
    searchEmpty.hidden = true;
    message.textContent = "";
    message.classList.remove("error-message");
});

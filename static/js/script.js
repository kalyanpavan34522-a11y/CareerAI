
// =================================
// CAREERAI LOGIN INTERACTIONS
// =================================

// Password show / hide

const password = document.getElementById("password");
const togglePassword = document.getElementById("togglePassword");
const eyeIcon = document.getElementById("eyeIcon");

togglePassword.addEventListener("click", function () {

    const isPasswordHidden = password.type === "password";

    password.type = isPasswordHidden ? "text" : "password";

    togglePassword.setAttribute(
        "aria-label",
        isPasswordHidden ? "Hide password" : "Show password"
    );

    togglePassword.title = isPasswordHidden
        ? "Hide password"
        : "Show password";

    eyeIcon.innerHTML = isPasswordHidden
        ? `
            <path d="M3 3L21 21"/>
            <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/>
            <path d="M9.9 5.2A11 11 0 0 1 12 5
            c6.4 0 10 7 10 7a14 14 0 0 1-3 3.8"/>
            <path d="M6.2 6.2A14 14 0 0 0 2 12
            s3.6 7 10 7a10 10 0 0 0 5.8-1.8"/>
          `
        : `
            <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7Z"/>
            <circle cx="12" cy="12" r="3"/>
          `;

});


// Login form

const loginForm = document.getElementById("loginForm");

loginForm.addEventListener("submit", function (event) {

    event.preventDefault();

    const email = document.getElementById("email").value;

    alert(
        "Welcome to CareerAI!\n\n" +
        "Email entered: " + email +
        "\n\nReal account authentication will be connected next."
    );

});


// Forgot password

document.getElementById("forgotPassword").addEventListener(
    "click",
    function () {
        alert("Password recovery will be added soon.");
    }
);


// Google login

document.getElementById("googleLogin").addEventListener(
    "click",
    function () {
        alert("Google authentication will be configured later.");
    }
);


// GitHub login

document.getElementById("githubLogin").addEventListener(
    "click",
    function () {
        alert("GitHub authentication will be configured later.");
    }
);

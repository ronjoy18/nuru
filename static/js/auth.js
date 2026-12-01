document.addEventListener("DOMContentLoaded", function () {
  const loginForm = document.getElementById('loginForm');
  if (loginForm) {
    loginForm.addEventListener('submit', handleLogin);
  }

  const registerForm = document.getElementById('registerForm');
  if (registerForm) {
    registerForm.addEventListener('submit', handleRegister);
  }

  const regPasswordInput = document.getElementById('regPassword');
  const regPasswordConfirm = document.getElementById('regPasswordConfirm');
  const privacyCheckbox = document.getElementById('privacyCheckbox');

  if (regPasswordInput) {
    regPasswordInput.addEventListener('input', checkValidationCriteria);
  }
  if (regPasswordConfirm) {
    regPasswordConfirm.addEventListener('input', checkValidationCriteria);
  }
  if (privacyCheckbox) {
    privacyCheckbox.addEventListener('change', checkValidationCriteria);
  }
});

function checkValidationCriteria() {
  const password = document.getElementById('regPassword').value;
  const confirmPassword = document.getElementById('regPasswordConfirm').value;
  const lengthCheck = document.getElementById('lengthCheck');
  const upperCheck = document.getElementById('upperCheck');
  const numberCheck = document.getElementById('numberCheck');
  const specialCheck = document.getElementById('specialCheck');
  const submitBtn = document.getElementById('regSubmitBtn');
  const privacyCheckbox = document.getElementById('privacyCheckbox');

  if (!lengthCheck || !submitBtn) return;

  const hasLength = password.length >= 8;
  const hasUpper = /[A-Z]/.test(password);
  const hasNumber = /[0-9]/.test(password);
  const hasSpecial = /[!@#$%^&*(),.?":{}|<>]/.test(password);
  const passwordsMatch = password === confirmPassword && password !== "";

  updateConditionUI(lengthCheck, hasLength);
  updateConditionUI(upperCheck, hasUpper);
  updateConditionUI(numberCheck, hasNumber);
  updateConditionUI(specialCheck, hasSpecial);

  const privacyAgreed = privacyCheckbox ? privacyCheckbox.checked : false;

  if (hasLength && hasUpper && hasNumber && hasSpecial && passwordsMatch && privacyAgreed) {
    submitBtn.removeAttribute('disabled');
    submitBtn.style.opacity = '1';
    submitBtn.style.cursor = 'pointer';
  } else {
    submitBtn.setAttribute('disabled', 'true');
    submitBtn.style.opacity = '0.6';
    submitBtn.style.cursor = 'not-allowed';
  }
}

function updateConditionUI(element, isValid) {
  if (!element) return;
  if (isValid) {
    element.style.color = 'var(--success-green)';
    element.style.fontWeight = '600';
  } else {
    element.style.color = 'red';
    element.style.fontWeight = 'normal';
  }
}

async function handleLogin(e) {
  e.preventDefault();
  const username = document.getElementById('loginUsername').value.trim();
  const password = document.getElementById('loginPassword').value;
  const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

  try {
    const response = await fetch('/api/auth/login/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
      body: JSON.stringify({ username, password })
    });
    const data = await response.json();
    if (response.ok && data.success) {
      window.location.href = "/profile/dashboard/";
    } else {
      alert(data.message || "Invalid login credentials or account inactive.");
    }
  } catch (err) {
    alert("Network error connecting to authentication server.");
  }
}

async function handleRegister(e) {
  e.preventDefault();
  const username = document.getElementById('regUsername').value.trim();
  const email = document.getElementById('regEmail').value.trim();
  const phone = document.getElementById('regPhone').value.trim();
  const password = document.getElementById('regPassword').value;
  const password_confirm = document.getElementById('regPasswordConfirm').value;
  const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

  if (password !== password_confirm) {
    alert("Passwords do not match.");
    return;
  }

  try {
    const response = await fetch('/api/auth/register/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
      body: JSON.stringify({ username, email, phone, password, password_confirm })
    });
    const data = await response.json();
    if (response.ok && data.success) {
      alert("Registration initiated! Check your email for the activation OTP.");
      document.getElementById('registerForm').style.display = 'none';
      document.getElementById('regOtpVerifyForm').style.display = 'block';
    } else {
      alert(data.message || JSON.stringify(data));
    }
  } catch (err) {
    alert("Network error processing registration.");
  }
}

async function verifyRegistrationOTP(e) {
  e.preventDefault();
  const email = document.getElementById('regEmail').value.trim();
  const otp = document.getElementById('regEnteredOtp').value.trim();
  const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

  try {
    const response = await fetch('/api/auth/verify-registration-otp/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
      body: JSON.stringify({ email, otp })
    });
    const data = await response.json();
    if (response.ok && data.success) {
      alert("Account successfully verified and activated! You can now log in.");
      closePopup('registerPopup');
      openPopup('loginPopup');
    } else {
      alert(data.message || "Invalid OTP verification code.");
    }
  } catch (err) {
    alert("Error communicating with verification server.");
  }
}

async function requestOTP() {
  const email = document.getElementById('recoveryEmail').value.trim();
  if (!email) {
    alert("Please enter your registered email address.");
    return;
  }
  const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

  try {
    const response = await fetch('/api/auth/send-otp/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
      body: JSON.stringify({ email })
    });
    const data = await response.json();
    if (response.ok && data.success) {
      document.getElementById('otpRequestStep').style.display = 'none';
      document.getElementById('otpVerifyStep').style.display = 'block';
    } else {
      alert(data.message || "Failed to dispatch OTP.");
    }
  } catch (err) {
    alert("Error sending OTP request.");
  }
}

async function verifyOTPAndReset() {
  const email = document.getElementById('recoveryEmail').value.trim();
  const otp = document.getElementById('enteredOtp').value.trim();
  const new_password = document.getElementById('newPassword').value;
  const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

  try {
    const response = await fetch('/api/auth/reset-password/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
      body: JSON.stringify({ email, otp, new_password })
    });
    const data = await response.json();
    if (response.ok && data.success) {
      alert("Password successfully reset! You can now sign in.");
      closePopup('forgotPopup');
      openPopup('loginPopup');
    } else {
      alert(data.message || "Invalid OTP or password reset failed.");
    }
  } catch (err) {
    alert("Error resetting password.");
  }
}

function openPopup(id) { document.getElementById(id).classList.add('active'); }
function closePopup(id) { document.getElementById(id).classList.remove('active'); }
function switchModal(closeId, openId) { closePopup(closeId); openPopup(openId); }
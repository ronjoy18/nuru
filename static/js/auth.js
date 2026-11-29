/**
 * Nuru Business Authentication Script (auth.js)
 * Handles Sign In, Real-time Password Strength Checking, Privacy Policy Validation, and OTP Recovery.
 */

document.addEventListener("DOMContentLoaded", function () {
  // 1. Login Form Event Listener
  const loginForm = document.getElementById('loginForm');
  if (loginForm) {
    loginForm.addEventListener('submit', handleLogin);
  }

  // 2. Password Strength & Privacy Check Listener
  const regPasswordInput = document.getElementById('regPassword');
  const privacyCheckbox = document.getElementById('privacyCheckbox');

  if (regPasswordInput) {
    regPasswordInput.addEventListener('input', function (e) {
      checkPasswordStrength(e.target.value);
    });
  }

  if (privacyCheckbox) {
    privacyCheckbox.addEventListener('change', function () {
      if (regPasswordInput) {
        checkPasswordStrength(regPasswordInput.value);
      }
    });
  }
});

// Real-Time Password Character Checker
function checkPasswordStrength(password) {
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

  updateConditionUI(lengthCheck, hasLength);
  updateConditionUI(upperCheck, hasUpper);
  updateConditionUI(numberCheck, hasNumber);
  updateConditionUI(specialCheck, hasSpecial);

  const privacyAgreed = privacyCheckbox ? privacyCheckbox.checked : false;

  if (hasLength && hasUpper && hasNumber && hasSpecial && privacyAgreed) {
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

// Handle Login Submission via AJAX
async function handleLogin(e) {
  e.preventDefault();
  const username = document.getElementById('loginUsername').value.trim();
  const password = document.getElementById('loginPassword').value;

  const res = await apiRequest('/api/auth/login/', 'POST', { username, password });
  if (res.ok && res.data.success) {
    window.location.href = "/profile/dashboard/";
  } else {
    alert(res.data.message || "Invalid login credentials.");
  }
}

// Forgot Password: Step 1 - Request OTP
async function requestOTP() {
  const email = document.getElementById('recoveryEmail').value.trim();
  if (!email) {
    alert("Please enter your registered email address.");
    return;
  }

  const res = await apiRequest('/api/auth/send-otp/', 'POST', { email });
  if (res.ok && res.data.success) {
    document.getElementById('otpRequestStep').style.display = 'none';
    document.getElementById('otpVerifyStep').style.display = 'block';
  } else {
    alert(res.data.message || "Failed to dispatch OTP.");
  }
}

// Forgot Password: Step 2 - Verify OTP & Reset Password
async function verifyOTPAndReset() {
  const email = document.getElementById('recoveryEmail').value.trim();
  const otp = document.getElementById('enteredOtp').value.trim();
  const new_password = document.getElementById('newPassword').value;

  if (!otp || !new_password) {
    alert("Please fill in both the OTP and the new password.");
    return;
  }

  const res = await apiRequest('/api/auth/reset-password/', 'POST', { email, otp, new_password });
  if (res.ok && res.data.success) {
    alert("Password successfully reset! You can now sign in.");
    closePopup('forgotPopup');
    openPopup('loginPopup');
  } else {
    alert(res.data.message || "Invalid OTP or password reset failed.");
  }
}
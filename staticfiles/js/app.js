/**
 * Nuru Business Application - Global App Script (app.js)
 * Handles global navigation drawers, popup overlays, and common UI utilities.
 */

// Toggle Three-Dash Sidebar Navigation Menu
function toggleSidebar() {
  const sidebar = document.getElementById('sidebarMenu');
  if (sidebar) {
    sidebar.classList.toggle('active');
  }
}

// Universal Popup Modal Controller
function openPopup(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.add('active');
  }
}

function closePopup(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.remove('active');
  }
}

function switchModal(closeId, openId) {
  closePopup(closeId);
  openPopup(openId);
}

// Helper: Extract Django CSRF Token from cookies or DOM forms
function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

const csrftoken = getCookie('csrftoken') || document.querySelector('[name=csrfmiddlewaretoken]')?.value;

// Generic Fetch Wrapper for REST API calls
async function apiRequest(url, method = 'GET', data = null) {
  const headers = {
    'Content-Type': 'application/json',
    'X-CSRFToken': csrftoken
  };

  const options = {
    method: method,
    headers: headers
  };

  if (data && (method === 'POST' || method === 'PUT' || method === 'PATCH')) {
    options.body = JSON.stringify(data);
  }

  try {
    const response = await fetch(url, options);
    if (response.status === 204) return { success: true };
    
    const result = await response.json();
    return { ok: response.ok, status: response.status, data: result };
  } catch (error) {
    console.error("API Request Error:", error);
    return { ok: false, status: 500, data: { error: "Network connection error." } };
  }
}
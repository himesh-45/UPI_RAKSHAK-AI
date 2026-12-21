const BASE_URL = '/api';

// Turns any failed response (or a network failure) into a readable message.
// FastAPI sends `detail` as a string for our own errors and as a list for validation errors.
async function failureMessage(res, fallback) {
  let detail;
  try {
    detail = (await res.json()).detail;
  } catch {
    detail = undefined;
  }
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail.map((d) => (typeof d?.msg === 'string' ? d.msg : '')).filter(Boolean).join(' ') || fallback;
  }
  if (res.status === 429) return 'Too many requests. Please wait a moment and try again.';
  if (res.status === 413) return 'That file is too large.';
  if (res.status >= 500) return 'The server had a problem. Please try again in a moment.';
  return fallback;
}

// fetch that reports "server unreachable" as a readable error instead of "Failed to fetch".
async function request(url, options, unreachable) {
  try {
    return await fetch(url, options);
  } catch {
    throw new Error(unreachable);
  }
}

export async function analyzeText(text, language = 'auto', saveHistory = true, dataSource = 'live_user') {
  const res = await fetch(`${BASE_URL}/analyze/text`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, language, save_history: saveHistory, data_source: dataSource })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Text analysis failed');
  }
  return res.json();
}

export async function analyzeUrl(url, saveHistory = true, dataSource = 'live_user', language = 'auto') {
  const res = await fetch(`${BASE_URL}/analyze/url`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, language, save_history: saveHistory, data_source: dataSource })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'URL analysis failed');
  }
  return res.json();
}

export async function analyzeImage(formData) {
  const res = await request(`${BASE_URL}/analyze/image`, {
    method: 'POST',
    body: formData
  }, 'Could not reach the server to check the screenshot. Check your connection and try again.');
  if (!res.ok) throw new Error(await failureMessage(res, 'The screenshot could not be analysed.'));
  return res.json();
}

export async function chatAssistant(message, language = 'en', history = []) {
  const res = await fetch(`${BASE_URL}/assistant/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, language, history })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Assistant request failed');
  }
  return res.json();
}

export async function submitThreatReport(reportData) {
  const res = await fetch(`${BASE_URL}/report`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(reportData)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to submit report');
  }
  const data = await res.json();
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('upi-admin-alert-trigger', {
      detail: {
        type: 'case_filed',
        category: reportData.scam_category || 'general_fraud',
        title: `🚨 New Case Filed: ${(reportData.scam_category || 'general_fraud').replace(/_/g, ' ').toUpperCase()}`,
        content: reportData.suspicious_content || '',
        comments: reportData.comments || '',
        timestamp: new Date().toISOString()
      }
    }));
  }
  return data;
}

export async function getAdminAlerts(token, limit = 30) {
  const res = await fetch(`${BASE_URL}/dashboard/alerts?limit=${limit}`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to fetch admin alerts');
  }
  return res.json();
}

export async function markAdminAlertsRead(token) {
  const res = await fetch(`${BASE_URL}/dashboard/alerts/mark-read`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to mark alerts as read');
  }
  return res.json();
}

export async function getDashboardStats(scope = 'all', dataSource = 'live_user') {
  const res = await fetch(`${BASE_URL}/dashboard/stats?scope=${scope}&data_source=${dataSource}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to load dashboard statistics');
  }
  return res.json();
}

export async function loginAdmin(email, password) {
  const res = await fetch(`${BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Invalid email or password');
  }
  return res.json();
}

export async function getAdminMe(token) {
  const res = await fetch(`${BASE_URL}/auth/me`, {
    headers: { 'Authorization': `Bearer ${token}` }
  });
  if (!res.ok) {
    throw new Error('Unauthorized');
  }
  return res.json();
}

export async function analyzeVpa(vpa, payeeName = '', amount = null, isCollect = false) {
  const res = await request(`${BASE_URL}/analyze/vpa`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      vpa,
      payee_name: payeeName,
      amount: amount ? parseFloat(amount) : null,
      is_collect: isCollect
    })
  }, 'Could not reach the server to check this UPI ID. Check your connection and try again.');
  if (!res.ok) throw new Error(await failureMessage(res, 'The UPI ID could not be checked.'));
  return res.json();
}

export async function analyzeBatch(items) {
  const res = await fetch(`${BASE_URL}/analyze/batch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ items })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Batch analysis failed');
  }
  return res.json();
}

export async function submitFeedback(feedbackData) {
  const res = await fetch(`${BASE_URL}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(feedbackData)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to submit feedback');
  }
  const data = await res.json();
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('upi-admin-alert-trigger', {
      detail: {
        type: 'user_feedback',
        title: `💬 User Feedback: ${feedbackData.is_correct ? 'Confirmed Correct' : 'Reported Correction'}`,
        content: feedbackData.input_text || '',
        comments: feedbackData.feedback_notes || '',
        is_correct: feedbackData.is_correct,
        timestamp: new Date().toISOString()
      }
    }));
  }
  return data;
}

export async function getHealth() {
  const res = await fetch(`${BASE_URL}/health`);
  if (!res.ok) {
    throw new Error('Health check failed');
  }
  return res.json();
}

export async function lookupReputation(entityType, entityValue) {
  const params = new URLSearchParams({ entity_type: entityType, entity_value: entityValue });
  const res = await fetch(`${BASE_URL}/reputation/lookup?${params.toString()}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Reputation lookup failed');
  }
  return res.json();
}

export async function submitCommunityReport(reportData) {
  const res = await fetch(`${BASE_URL}/reputation/report`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(reportData)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to submit community report');
  }
  const data = await res.json();
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('upi-admin-alert-trigger', {
      detail: {
        type: 'community_flag',
        title: `⚠️ Flagged Entity: ${reportData.entity_value} (${reportData.entity_type})`,
        content: reportData.evidence_text || '',
        category: reportData.scam_category,
        timestamp: new Date().toISOString()
      }
    }));
  }
  return data;
}

export async function submitReputationDispute(disputeData) {
  const res = await fetch(`${BASE_URL}/reputation/dispute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(disputeData)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to submit dispute');
  }
  return res.json();
}

export async function getPendingModeration(token) {
  const res = await fetch(`${BASE_URL}/reputation/admin/pending`, {
    headers: {
      Authorization: `Bearer ${token}`
    }
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to fetch moderation queue');
  }
  return res.json();
}

export async function resolveModerationReport(reportId, action, token) {
  const res = await fetch(`${BASE_URL}/reputation/admin/resolve`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify({ report_id: reportId, action })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to resolve report');
  }
  return res.json();
}

export async function resolveModerationDispute(disputeId, action, token) {
  const res = await fetch(`${BASE_URL}/reputation/admin/resolve-dispute`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify({ dispute_id: disputeId, action })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to resolve dispute');
  }
  return res.json();
}

export async function seedDemoModeration(token) {
  const res = await fetch(`${BASE_URL}/reputation/admin/seed-demo`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`
    }
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to seed demo moderation items');
  }
  return res.json();
}

export async function exportStudyCsv(token) {
  const res = await fetch(`${BASE_URL}/study/export`, {
    headers: {
      Authorization: `Bearer ${token}`
    }
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to export study CSV');
  }
  return res.blob();
}

export async function getAdminSystemInfo(token) {
  const res = await fetch(`${BASE_URL}/admin/system-info`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to load admin system telemetry');
  return res.json();
}

export async function getAdminReports(token, statusFilter = 'ALL') {
  const res = await fetch(`${BASE_URL}/admin/reports?status_filter=${statusFilter}`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to load incident reports');
  return res.json();
}

export async function updateAdminReportStatus(reportId, newStatus, token) {
  const res = await fetch(`${BASE_URL}/admin/reports/${reportId}/status?status=${newStatus}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to update report status');
  return res.json();
}

export async function getAdminEntities(token) {
  const res = await fetch(`${BASE_URL}/admin/entities`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to load flagged entities');
  return res.json();
}

export async function addAdminEntity(entityType, entityValue, scamCategory, token) {
  const res = await fetch(`${BASE_URL}/admin/entities?entity_type=${entityType}&entity_value=${encodeURIComponent(entityValue)}&scam_category=${scamCategory}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to add community entity');
  return res.json();
}

export async function deleteAdminEntity(entityId, token) {
  const res = await fetch(`${BASE_URL}/admin/entities/${entityId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to remove entity');
  return res.json();
}

export async function export1930Incidents(format = 'csv', token) {
  const res = await fetch(`${BASE_URL}/admin/export/1930?export_format=${format}`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to export 1930 incident dossier');
  if (format === 'json') return res.json();
  return res.blob();
}

export async function getAdminAuditLog(limit = 50, offset = 0, dataSource = 'all', token) {
  const res = await fetch(`${BASE_URL}/admin/audit-log?limit=${limit}&offset=${offset}&data_source=${dataSource}`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  if (!res.ok) throw new Error('Failed to load admin audit log');
  return res.json();
}




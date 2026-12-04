export const ANALYTICS_EVENTS = {
  AUTH_LOGIN_SUCCESS: "auth_login_success",
  AUTH_LOGIN_FAILURE: "auth_login_failure",
  AUTH_LOGOUT: "auth_logout",
  CLAIM_SUBMITTED: "claim_submitted",
  CLAIM_STREAM_CONNECTED: "claim_stream_connected",
  CLAIM_STREAM_EVENT: "claim_stream_event",
  CLAIM_STREAM_ERROR: "claim_stream_error",
  CLAIM_RE_EVALUATED: "claim_re_evaluated",
  CLAIM_FINALIZED: "claim_finalized",
  NOTIFICATION_READ: "notification_read",
  THEME_CHANGED: "theme_changed",
  CLIENT_ERROR: "client_error",
} as const;

export type AnalyticsEvent =
  (typeof ANALYTICS_EVENTS)[keyof typeof ANALYTICS_EVENTS];


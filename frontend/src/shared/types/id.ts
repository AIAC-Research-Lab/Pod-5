declare const brand: unique symbol;

export type Brand<T, B extends string> = T & { readonly [brand]: B };

export type UserId = Brand<string, "UserId">;
export type SessionId = Brand<string, "SessionId">;
export type ClaimId = Brand<string, "ClaimId">;
export type NotificationId = Brand<string, "NotificationId">;

export const toUserId = (value: string): UserId => value as UserId;
export const toSessionId = (value: string): SessionId => value as SessionId;
export const toClaimId = (value: string): ClaimId => value as ClaimId;
export const toNotificationId = (value: string): NotificationId =>
  value as NotificationId;


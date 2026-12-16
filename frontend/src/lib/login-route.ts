export const mobileQuery = "(pointer: coarse), (max-width: 760px)";

export function loginRoute(passwordRequired: boolean, mobile = window.matchMedia(mobileQuery).matches) {
  if (passwordRequired) return "/app/account";
  return mobile ? "/app/mode" : "/app";
}

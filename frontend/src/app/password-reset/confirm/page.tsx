import PasswordResetConfirmForm from "./password-reset-confirm-form";

type SearchParams = Promise<{
  uid?: string | string[];
  token?: string | string[];
}>;

export default async function ConfirmPasswordResetPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const params = await searchParams;
  const uid = Array.isArray(params.uid) ? params.uid[0] ?? "" : params.uid ?? "";
  const token = Array.isArray(params.token) ? params.token[0] ?? "" : params.token ?? "";

  return <PasswordResetConfirmForm uid={uid} token={token} />;
}

import { useMutation, useQueryClient } from '@tanstack/react-query';

import type { AccountDeleteIn, PasswordChangeIn, UserOut, UserUpdate } from '@/types/api';

import { http } from '../http';
import { authKeys } from './auth';

export async function updateMe(input: UserUpdate): Promise<UserOut> {
  const { data } = await http.patch<UserOut>('/users/me', input);
  return data;
}

/** 204 · 400 `invalid_current_password`. */
export async function changePassword(input: PasswordChangeIn): Promise<void> {
  await http.post('/users/me/password', input, { skipUnauthorizedEvent: true });
}

/** Patient / caregiver only: deletes the account (and, for patients, all their data and files). */
export async function deleteMe(input: AccountDeleteIn): Promise<void> {
  await http.delete('/users/me', { data: input, skipUnauthorizedEvent: true });
}

/** Updates the profile and refreshes the cached current user (useAuth().user). */
export function useUpdateMe() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: updateMe,
    onSuccess: (user) => {
      queryClient.setQueryData(authKeys.me(), user);
    },
  });
}

export function useChangePassword() {
  return useMutation({ mutationFn: changePassword });
}

/** After success, end the session with `useAuth().logout({ callServer: false })`. */
export function useDeleteMe() {
  return useMutation({ mutationFn: deleteMe });
}

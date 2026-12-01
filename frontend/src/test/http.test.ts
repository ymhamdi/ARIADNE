import {
  AxiosError,
  AxiosHeaders,
  type AxiosAdapter,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from 'axios';
import { describe, expect, it, vi } from 'vitest';

import { AUTH_UNAUTHORIZED_EVENT, storeToken } from '@/contexts/authStorage';
import {
  ApiError,
  cleanParams,
  filenameFromContentDisposition,
  http,
  normalizeApiError,
  toApiError,
} from '@/services/http';

function config(): InternalAxiosRequestConfig {
  return { headers: new AxiosHeaders(), url: '/test' };
}

function responseError(status: number, data: unknown): AxiosError {
  const cfg = config();
  const response: AxiosResponse = { status, statusText: '', data, headers: {}, config: cfg };
  return new AxiosError('Request failed', AxiosError.ERR_BAD_RESPONSE, cfg, null, response);
}

function rejectingAdapter(status: number, data: unknown, seen?: { auth?: unknown }): AxiosAdapter {
  return async (cfg) => {
    if (seen) seen.auth = cfg.headers.get('Authorization');
    const response: AxiosResponse = { status, statusText: '', data, headers: {}, config: cfg };
    throw new AxiosError('Request failed', AxiosError.ERR_BAD_REQUEST, cfg, null, response);
  };
}

describe('ApiError normalisation', () => {
  it('maps the backend error envelope {error: {code, message, details}}', () => {
    const error = toApiError(
      responseError(409, {
        error: {
          code: 'email_already_registered',
          message: 'Cette adresse e-mail est déjà utilisée.',
        },
      }),
    );
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(409);
    expect(error.code).toBe('email_already_registered');
    expect(error.message).toBe('Cette adresse e-mail est déjà utilisée.');
    expect(error.is('email_already_registered')).toBe(true);
  });

  it('exposes 422 details as field errors without the "body." prefix', () => {
    const error = toApiError(
      responseError(422, {
        error: {
          code: 'validation_error',
          message: 'Données invalides.',
          details: [
            { field: 'body.password', message: 'Trop court.' },
            { field: 'email', message: 'Adresse invalide.' },
            { unexpected: true },
          ],
        },
      }),
    );
    expect(error.code).toBe('validation_error');
    expect(error.fieldErrors).toEqual([
      { field: 'password', message: 'Trop court.' },
      { field: 'email', message: 'Adresse invalide.' },
    ]);
  });

  it('falls back to a French message when the body is not an envelope', () => {
    const error = toApiError(responseError(500, '<html>Internal Server Error</html>'));
    expect(error.status).toBe(500);
    expect(error.code).toBe('server_error');
    expect(error.message).toBe('Le serveur a rencontré un problème. Veuillez réessayer plus tard.');
  });

  it('tolerates the default FastAPI {detail} shape', () => {
    const error = toApiError(responseError(404, { detail: 'Not Found' }));
    expect(error.code).toBe('not_found');
    expect(error.message).toBe('Not Found');
  });

  it('reports network failures with status 0', () => {
    const error = toApiError(new AxiosError('Network Error', AxiosError.ERR_NETWORK, config()));
    expect(error.status).toBe(0);
    expect(error.code).toBe('network_error');
    expect(error.isNetworkError).toBe(true);
    expect(error.message).toMatch(/Impossible de joindre le serveur WASSEL CARE/);
  });

  it('reports timeouts', () => {
    const error = toApiError(new AxiosError('timeout', AxiosError.ECONNABORTED, config()));
    expect(error.code).toBe('timeout');
  });

  it('reads the envelope of Blob error bodies (file downloads)', async () => {
    const body = new Blob(
      [JSON.stringify({ error: { code: 'download_not_permitted', message: 'Non autorisé.' } })],
      { type: 'application/json' },
    );
    const error = await normalizeApiError(responseError(403, body));
    expect(error.status).toBe(403);
    expect(error.code).toBe('download_not_permitted');
    expect(error.message).toBe('Non autorisé.');
  });

  it('wraps unknown values and keeps ApiError instances unchanged', () => {
    const apiError = new ApiError({ status: 400, code: 'bad', message: 'Erreur.' });
    expect(toApiError(apiError)).toBe(apiError);
    const unknown = toApiError(new TypeError('x is undefined'));
    expect(unknown.code).toBe('unknown_error');
    expect(unknown.message).toBe('Une erreur inattendue est survenue. Veuillez réessayer.');
  });
});

describe('http client', () => {
  it('sends the bearer token and turns a 401 into an "unauthorized" event', async () => {
    storeToken('jwt-test-token', 3600);
    const listener = vi.fn();
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, listener);
    const seen: { auth?: unknown } = {};
    await expect(
      http.get('/auth/me', {
        adapter: rejectingAdapter(
          401,
          { error: { code: 'not_authenticated', message: 'Session expirée.' } },
          seen,
        ),
      }),
    ).rejects.toMatchObject({ status: 401, code: 'not_authenticated' });
    expect(seen.auth).toBe('Bearer jwt-test-token');
    expect(listener).toHaveBeenCalledTimes(1);
    window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, listener);
  });

  it('does not end the session for a failed login (no token sent)', async () => {
    const listener = vi.fn();
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, listener);
    const error: unknown = await http
      .post(
        '/auth/login',
        {},
        {
          adapter: rejectingAdapter(401, {
            error: { code: 'invalid_credentials', message: 'Identifiants incorrects.' },
          }),
        },
      )
      .catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(listener).not.toHaveBeenCalled();
    window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, listener);
  });
});

describe('helpers', () => {
  it('drops empty query parameters', () => {
    expect(cleanParams({ q: '', category: undefined, limit: 50, cnam: false, city: null })).toEqual(
      {
        limit: 50,
        cnam: false,
      },
    );
  });

  it('parses Content-Disposition file names', () => {
    expect(filenameFromContentDisposition('attachment; filename="bilan.pdf"')).toBe('bilan.pdf');
    expect(
      filenameFromContentDisposition("inline; filename*=UTF-8''compte%20rendu%C3%A9.pdf"),
    ).toBe('compte rendué.pdf');
    expect(filenameFromContentDisposition(undefined)).toBeNull();
  });
});

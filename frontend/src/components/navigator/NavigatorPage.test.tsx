import { configure, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import NavigatorPage from '@/pages/patient/NavigatorPage';
import { ApiError } from '@/services/http';
import { makeUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/utils';
import type { CenterOut, NavigatorResponse, NavigatorSearchIn } from '@/types/api';

// userEvent typing is slow on loaded machines: generous timeouts keep these flows deterministic.
configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 30_000 });

const { searchMock } = vi.hoisted(() => ({
  searchMock: vi.fn<(input: NavigatorSearchIn) => Promise<NavigatorResponse>>(),
}));

vi.mock('@/services/api/navigator', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/services/api/navigator')>();
  const { useMutation } = await import('@tanstack/react-query');
  return {
    ...actual,
    useNavigatorSearch: () =>
      useMutation({ mutationFn: (input: NavigatorSearchIn) => searchMock(input) }),
  };
});
vi.mock('@/services/api/directory', () => ({
  useSpecialties: () => ({
    isPending: false,
    isError: false,
    data: [
      { code: 'cardiology', name_fr: 'Cardiologie', name_en: 'Cardiology', name_ar: '' },
      { code: 'general_medicine', name_fr: 'Médecine générale', name_en: 'GP', name_ar: '' },
    ],
  }),
  useGovernorates: () => ({
    isPending: false,
    isError: false,
    data: [{ name: 'Tunis', name_ar: '', latitude: 36.8, longitude: 10.18 }],
  }),
}));
vi.mock('@/services/api/ai', () => ({
  useAIStatus: () => ({ isPending: true, isError: false, data: undefined }),
}));
vi.mock('@/components/directory/CentersMap', () => ({ default: () => <div data-testid="map" /> }));

const center: CenterOut = {
  id: 7,
  name: 'Centre Cardio Démo (fictif)',
  center_type: 'private_clinic',
  governorate: 'Tunis',
  city: 'Tunis',
  address: '1 rue Exemple',
  phone: null,
  email: null,
  latitude: 36.8,
  longitude: 10.18,
  coordinates_are_approximate: true,
  languages: ['fr'],
  wheelchair_accessible: null,
  public_transport_accessible: false,
  public_transport_info: null,
  parking_available: null,
  opening_hours: null,
  cnam_convention: true,
  cost_info: null,
  source: 'Données de démonstration',
  source_url: null,
  verification_status: 'synthetic_demo',
  verified_at: null,
  verification_note: null,
  is_active: true,
  services: [
    {
      id: 70,
      center_id: 7,
      specialty_code: 'cardiology',
      specialty_name: 'Cardiologie',
      name: 'Consultation de cardiologie',
      service_type: 'consultation',
      description: null,
      telemedicine_available: null,
      appointment_required: true,
      availability_info: null,
      availability_verified_at: null,
      is_active: true,
    },
  ],
  created_at: '2026-11-01T09:00:00+00:00',
  updated_at: '2026-11-01T09:00:00+00:00',
};

function response(overrides: Partial<NavigatorResponse> = {}): NavigatorResponse {
  return {
    mode: 'ai',
    interaction_id: 1,
    criteria: {
      requested_service: 'Cardiologie',
      requested_service_code: 'cardiology',
      location: 'Tunis',
      location_resolved: true,
      governorates: ['Tunis'],
      preferences: ['wheelchair_access', 'public_transport'],
      missing_information: [],
      search_status: 'ready',
    },
    results: [
      {
        center,
        matched_service_ids: [70],
        score: 3,
        distance_km: 2.4,
        in_requested_location: true,
        match_reasons: [
          {
            criterion: 'service',
            matched: true,
            label: 'Spécialité demandée : Cardiologie',
            evidence: 'Service enregistré : « Consultation de cardiologie » (n° 70)',
          },
          {
            criterion: 'wheelchair_access',
            matched: null,
            label: 'Accès en fauteuil roulant',
            evidence: "Information non disponible dans l'annuaire",
          },
          {
            criterion: 'public_transport',
            matched: false,
            label: 'Accès en transport public',
            evidence: 'Transport public : non',
          },
        ],
      },
    ],
    nearby_results: [],
    notices: [
      { code: 'synthetic_data', level: 'info', message: 'Annuaire de démonstration.' },
      {
        code: 'emergency_info',
        level: 'safety',
        message: "WASSEL CARE ne peut pas évaluer l'urgence. Urgence : 190 (SAMU).",
      },
    ],
    ai: { model: 'llama3.1:8b', prompt_version: 'navigator-v1', latency_ms: 2300 },
    ...overrides,
  };
}

function renderPage() {
  return renderWithProviders(<NavigatorPage />, {
    route: '/patient/navigator',
    path: '/patient/navigator',
    auth: { user: makeUser() },
  });
}

describe('NavigatorPage', () => {
  beforeEach(() => {
    searchMock.mockReset();
  });

  it('shows the AI error and a working structured (non-AI) search when the AI is unavailable', async () => {
    const user = userEvent.setup();
    searchMock
      .mockRejectedValueOnce(
        new ApiError({ status: 503, code: 'ai_unavailable', message: 'Ollama ne répond pas.' }),
      )
      .mockResolvedValueOnce(response({ mode: 'structured', ai: null }));
    renderPage();

    await user.type(screen.getByLabelText(/Votre demande/), 'cardiologue à Tunis');
    await user.click(screen.getByRole('button', { name: "Rechercher avec l'IA" }));

    expect(await screen.findByText("L'IA locale est indisponible")).toBeInTheDocument();
    expect(
      screen.getByText("Aucun résultat n'a été inventé à la place de l'IA."),
    ).toBeInTheDocument();
    expect(searchMock).toHaveBeenCalledWith({ query: 'cardiologue à Tunis' });

    const fallback = screen.getByRole('region', { name: 'Recherche par critères (sans IA)' });
    await user.click(within(fallback).getByRole('button', { name: "Rechercher dans l'annuaire" }));
    expect(
      await within(fallback).findByText('Choisissez une spécialité ou un type de service.'),
    ).toBeInTheDocument();

    await user.selectOptions(within(fallback).getByLabelText('Spécialité'), 'cardiology');
    await user.type(within(fallback).getByLabelText(/Lieu/), 'Tunis');
    await user.click(within(fallback).getByLabelText('Accès en fauteuil roulant'));
    await user.click(within(fallback).getByRole('button', { name: "Rechercher dans l'annuaire" }));

    await waitFor(() =>
      expect(searchMock).toHaveBeenLastCalledWith({
        criteria: {
          specialty_code: 'cardiology',
          service_type: null,
          location: 'Tunis',
          preferences: ['wheelchair_access'],
        },
      }),
    );
    expect(await screen.findByText('Critères choisis par vous')).toBeInTheDocument();
    expect(screen.queryByText("L'IA locale est indisponible")).not.toBeInTheDocument();
  });

  it('renders the safety notice first, AI criteria and match reasons (null = not available)', async () => {
    const user = userEvent.setup();
    searchMock.mockResolvedValueOnce(response());
    renderPage();

    const example = 'Je cherche un cardiologue à Tunis accessible en métro';
    await user.click(screen.getByRole('button', { name: example }));
    expect(searchMock).toHaveBeenCalledWith({ query: example });

    const safetyTitle = await screen.findByText("En cas d'urgence, appelez le 190 (SAMU)");
    const criteriaTitle = screen.getByRole('heading', { name: "Critères extraits par l'IA" });
    expect(
      safetyTitle.compareDocumentPosition(criteriaTitle) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(screen.getByRole('link', { name: /Appeler le 190/ })).toHaveAttribute('href', 'tel:190');
    expect(screen.getByText("Extrait par l'IA")).toBeInTheDocument();
    expect(screen.getByText(/Modèle llama3\.1:8b/)).toBeInTheDocument();

    const card = screen.getByRole('article', { name: 'Centre Cardio Démo (fictif)' });
    const reasons = within(card)
      .getAllByRole('listitem')
      .filter((item) => item.dataset.state);
    const unknown = reasons.find((item) => item.dataset.state === 'unknown');
    const notMatched = reasons.find((item) => item.dataset.state === 'notMatched');
    expect(unknown).toHaveTextContent('Accès en fauteuil roulant — Information non disponible');
    expect(unknown).not.toHaveTextContent('Ne correspond pas');
    expect(notMatched).toHaveTextContent('Accès en transport public — Ne correspond pas');
    expect(reasons.find((item) => item.dataset.state === 'matched')).toHaveTextContent(
      'Correspond',
    );

    expect(within(card).getByText(/≈ 2,4 km à vol d'oiseau \(estimation\)/)).toBeInTheDocument();
    expect(
      within(card).getByText("Disponibilité non vérifiée — contactez l'établissement"),
    ).toBeInTheDocument();
    expect(within(card).getAllByText('Données fictives').length).toBeGreaterThan(0);
    expect(within(card).getByRole('link', { name: /Noter un rendez-vous/ })).toHaveAttribute(
      'href',
      '/patient/care?tab=appointments',
    );
  });

  it('runs the first-line (general practice) structured search from the notice', async () => {
    const user = userEvent.setup();
    searchMock
      .mockResolvedValueOnce(
        response({
          criteria: {
            ...response().criteria,
            requested_service: null,
            requested_service_code: null,
            missing_information: [{ field: 'service', question: 'Quel type de service ?' }],
            search_status: 'needs_more_information',
          },
          results: [],
          notices: [
            {
              code: 'first_line_suggestion',
              level: 'info',
              message: "Le point d'entrée habituel est la médecine générale.",
            },
            { code: 'emergency_info', level: 'safety', message: 'Urgence : 190.' },
          ],
        }),
      )
      .mockResolvedValueOnce(response({ mode: 'structured', ai: null }));
    renderPage();

    await user.type(screen.getByLabelText(/Votre demande/), 'je ne sais pas qui consulter à Tunis');
    await user.click(screen.getByRole('button', { name: "Rechercher avec l'IA" }));
    expect(await screen.findByText('Quel type de service ?')).toBeInTheDocument();

    await user.click(
      screen.getByRole('button', { name: 'Chercher un médecin généraliste à Tunis' }),
    );
    await waitFor(() =>
      expect(searchMock).toHaveBeenLastCalledWith({
        criteria: {
          specialty_code: 'general_medicine',
          location: 'Tunis',
          preferences: ['wheelchair_access', 'public_transport'],
        },
      }),
    );
  });
});

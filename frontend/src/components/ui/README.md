# WASSEL CARE UI kit

Import everything from `@/components/ui`. Tokens live in `src/index.css` (`@theme`): use
`brand-*`, `mint-*`, `ink-*`, `success|warning|danger|info|ai|synthetic(-50|-100|-700)`. Secondary
text = `text-ink-600` (AA); `ink-500` only for icons / large text; control borders = `ink-400`.
Logical utilities (`ms-`, `pe-`, `start-`, `text-start`) keep Arabic RTL working.

**Lucide 1.x renamed icons**: `TriangleExclamationPoint` (was AlertTriangle/TriangleAlert),
`CircleExclamationPoint` (AlertCircle), `CircleQuestionMark` (HelpCircle), `LoaderCircle`
(Loader2), `Trash` (Trash2), `Building` (Building2), `Funnel` / `ListFilter` (Filter),
`ShieldExclamationPoint` (ShieldAlert). The type checker tells you when a name does not exist.

## Page skeleton (loading / empty / error are mandatory)

```tsx
const documents = useDocuments();
return (
  <>
    <PageHeader
      title={t('documents:title')}
      description={t('documents:intro')}
      actions={<ButtonLink to="/patient/documents/new" leftIcon={Upload}>{t('documents:add')}</ButtonLink>}
    />
    {documents.isPending ? (
      <LoadingState />
    ) : documents.isError ? (
      <ErrorState error={documents.error} onRetry={() => void documents.refetch()} retrying={documents.isFetching} />
    ) : documents.data.length === 0 ? (
      <EmptyState icon={FileText} title={t('documents:empty')} action={<ButtonLink to="…">…</ButtonLink>} />
    ) : (
      <Table caption={t('documents:title')} rows={documents.data} getRowKey={(d) => d.id} columns={[
        { key: 'title', header: t('documents:col.title'), primary: true, cell: (d) => <Link to={`/patient/documents/${d.id}`}>{d.title}</Link> },
        { key: 'date', header: t('documents:col.date'), cell: (d) => <DateText value={d.document_date} /> },
      ]} />
    )}
  </>
);
```

`PageHeader` renders the page `<h1>` and sets the tab title. `Table` is a real table from `md`
up and stacks into cards on phones (`primary` column = card title, `mobileLabel` for non-text
headers, `hideOnMobile`). `Pagination total limit offset onOffsetChange` pairs with `Page<T>`.

## Buttons and links

- `Button variant="primary|secondary|ghost|danger" size="sm|md|lg" loading leftIcon={Plus}` —
  `type` defaults to `"button"`, pass `type="submit"` in forms. `md`/`lg` are ≥ 44 px.
- `ButtonLink to="/x"` = router link with button look; `buttonClasses({variant, size})` for others
  (e.g. `<a href="tel:190">`).
- `IconButton icon={X} label="Fermer"` — `label` is mandatory (aria-label + tooltip).

## Forms (React Hook Form + Zod)

```tsx
<FormField label="Adresse e-mail" hint="…" required error={errors.email?.message}>
  <Input type="email" autoComplete="email" {...register('email')} />
</FormField>
<FormField label="Catégorie"><Select placeholder="Choisir…" options={[{ value, label }]} {...register('category')} /></FormField>
<Fieldset legend="Préférences" hint="…" error={…}>
  {codes.map((c) => <Checkbox key={c} value={c} label={…} {...register('prefs')} />)}
</Fieldset>
<Switch label="Autoriser le téléchargement" description="…" {...register('can_download')} />
```

`FormField` wires `id`, `aria-describedby` (hint + error), `aria-invalid`, `aria-required` into
`Input`, `PasswordInput`, `Textarea` and `Select`. Forms use `noValidate` + Zod messages.
`applyApiFieldErrors(error, setError, ['title', 'category'])` copies a 422 `validation_error`
onto fields (returns false → show `error.message` in an `<Alert variant="danger" live>`).

## Feedback

- `Alert variant="info|success|warning|danger|safety" title live actions` (`live` announces it).
- `const toast = useToast(); toast.success('Document ajouté.'); toast.error(title, description);`
- `Badge tone="neutral|brand|info|success|warning|danger|ai|synthetic" icon={…}` — always text.
- `Spinner`, `Skeleton`, `SkeletonText`, `StatCard label value icon hint tone`.

## Overlays (focus trap, Escape, aria-modal, focus returned to the opener)

```tsx
<Modal open={open} onClose={close} title="Modifier" footer={<Button type="submit">Enregistrer</Button>} onSubmit={save}>…</Modal>
<ConfirmDialog open={open} title="Révoquer l'accès ?" description="…" confirmLabel="Révoquer"
  loading={revoke.isPending} onConfirm={() => revoke.mutate(id)} onCancel={close} />
<Drawer open={open} onClose={close} title="Filtres" side="end|start|bottom">…</Drawer>
<Tabs label="Suivi" value={tab} onValueChange={setTab} items={[{ id: 'timeline', label: 'Chronologie', content: <Timeline /> }]} />
```

Every destructive action goes through `ConfirmDialog` (focus starts on "Annuler").

## Medical-safety components (use them everywhere they apply)

- `ProvenanceBadge origin="patient|document|consultation|clinician|ai" compact? label?` — teal,
  blue, green, green, violet "IA"; icon + text + "Origine :" for screen readers.
- `SyntheticDataBadge variant="full|short"` — amber dashed "Données fictives" / "Démo".
- `VerificationBadge kind="center" status={center.verification_status} verifiedAt={…}` or
  `kind="doctor" status={profile.verification_status}`.
- `SafetyNotice variant="banner|inline|prominent"` — AppShell already shows the banner on every
  signed-in screen; use `prominent` for the navigator's `emergency_info` notice.
- `AIStatusIndicator compact?` — "IA locale connectée / Modèle non installé / IA indisponible".
- `DateText value format="date|dateShort|datetime|time|relative"` (fr-FR, Africa/Tunis;
  "YYYY-MM-DD" never shifts) and `formatDate()` for strings.
- `null` booleans of the directory mean unknown: show `t('ui.notAvailable')`, never "Non".

## Routes, guards, API hooks, i18n (for page authors)

- Routes are declared in `src/routes.tsx` (lazy pages, default export). Pages render inside
  `AppShell` (sidebar / bottom nav / safety banner) and only provide their content.
- `useCurrentUser()` (never null in protected pages), `useAuth().hasRole('doctor')`.
- Server state only through `src/services/api/<domain>.ts` hooks; errors are `ApiError
  {status, code, message, details}` (`error.code === 'ai_unavailable'` → offer the non-AI path).
- Strings: `useTranslation('<namespace>')`; add `src/i18n/locales/fr/<namespace>.json` (auto-loaded,
  French complete). Shared labels: `common:actions.*`, `common:enum.<EnumName>.<value>`.
- Tests: `renderWithProviders(ui, { route, path, auth: { user: makeUser({ role: 'doctor' }) } })`
  from `src/test/utils.tsx`.

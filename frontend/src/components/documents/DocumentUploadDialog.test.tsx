import { configure, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from '@/services/http';
import { renderWithProviders } from '@/test/utils';
import type { DocumentDetailOut, DocumentUploadIn } from '@/types/api';

import { checkDocumentFile, formatFileSize, MAX_UPLOAD_BYTES } from './documentFile';
import { DocumentUploadDialog } from './DocumentUploadDialog';

// userEvent typing is slow on loaded machines: generous timeouts keep these flows deterministic.
configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 30_000 });

const { uploadMock } = vi.hoisted(() => ({
  uploadMock: vi.fn<(input: DocumentUploadIn) => Promise<DocumentDetailOut>>(),
}));

vi.mock('@/services/api/documents', async () => {
  const { useMutation } = await import('@tanstack/react-query');
  return {
    useUploadDocument: () =>
      useMutation({ mutationFn: (input: DocumentUploadIn) => uploadMock(input) }),
  };
});

function pdf(name = 'bilan.pdf', size = 2048): File {
  return new File([new Uint8Array(size)], name, { type: 'application/pdf' });
}

describe('checkDocumentFile', () => {
  it('accepts PDF / JPEG / PNG / WEBP within the size limit', () => {
    expect(checkDocumentFile(pdf())).toBeNull();
    expect(checkDocumentFile({ name: 'scan.webp', size: 10, type: 'image/webp' })).toBeNull();
    // Some browsers give no MIME type: the extension is used as a hint (the server checks bytes).
    expect(checkDocumentFile({ name: 'photo.JPG', size: 10, type: '' })).toBeNull();
  });

  it('rejects other types, empty files and files over the limit', () => {
    expect(checkDocumentFile({ name: 'notes.txt', size: 10, type: 'text/plain' })).toBe('fileType');
    expect(checkDocumentFile({ name: 'a.pdf', size: 0, type: 'application/pdf' })).toBe(
      'fileEmpty',
    );
    expect(
      checkDocumentFile({ name: 'big.pdf', size: MAX_UPLOAD_BYTES + 1, type: 'application/pdf' }),
    ).toBe('fileSize');
  });

  it('formats sizes in French units', () => {
    expect(formatFileSize(512)).toBe('512 o');
    expect(formatFileSize(1536 * 1024)).toBe('1,5 Mo');
  });
});

describe('DocumentUploadDialog', () => {
  beforeEach(() => uploadMock.mockReset());

  function renderDialog() {
    const onUploaded = vi.fn();
    renderWithProviders(<DocumentUploadDialog open onClose={vi.fn()} onUploaded={onUploaded} />);
    return { onUploaded };
  }

  it('explains missing fields and refuses an unsupported or oversized file without calling the server', async () => {
    const user = userEvent.setup({ applyAccept: false });
    renderDialog();

    await user.click(screen.getByRole('button', { name: 'Ajouter le document' }));
    expect(await screen.findByText('Choisissez un fichier à ajouter.')).toBeInTheDocument();
    expect(screen.getByText('Le titre doit contenir au moins 2 caractères.')).toBeInTheDocument();
    expect(screen.getByText('Choisissez une catégorie.')).toBeInTheDocument();

    const input = screen.getByLabelText('Choisir un fichier');
    await user.upload(input, new File(['texte'], 'notes.txt', { type: 'text/plain' }));
    expect(
      await screen.findByText('Format non accepté : choisissez un PDF, JPEG, PNG ou WEBP.'),
    ).toBeInTheDocument();

    await user.upload(
      screen.getByLabelText('Changer de fichier'),
      pdf('enorme.pdf', MAX_UPLOAD_BYTES + 1),
    );
    expect(await screen.findByText('Le fichier dépasse 10 Mo.')).toBeInTheDocument();
    expect(uploadMock).not.toHaveBeenCalled();
  });

  it('uploads a valid document and shows the server error (415) clearly', async () => {
    const user = userEvent.setup();
    uploadMock.mockRejectedValueOnce(
      new ApiError({
        status: 415,
        code: 'unsupported_file_type',
        message: "Le contenu du fichier n'est pas un format accepté.",
      }),
    );
    renderDialog();

    await user.upload(screen.getByLabelText('Choisir un fichier'), pdf());
    expect(screen.getByText('bilan.pdf')).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Titre/), 'Bilan sanguin');
    await user.selectOptions(screen.getByLabelText(/Catégorie/), 'lab_result');
    await user.click(screen.getByRole('button', { name: 'Ajouter le document' }));

    await waitFor(() => expect(uploadMock).toHaveBeenCalledTimes(1));
    expect(uploadMock.mock.calls[0]?.[0]).toMatchObject({
      title: 'Bilan sanguin',
      category: 'lab_result',
      document_date: null,
      notes: null,
      manual_text: null,
    });
    expect(await screen.findByText("Le document n'a pas été ajouté")).toBeInTheDocument();
    expect(
      screen.getByText("Le contenu du fichier n'est pas un PDF, JPEG, PNG ou WEBP valide."),
    ).toBeInTheDocument();
  });
});

/**
 * MELODI ERP — Profile Page Controller (Signature Pad & Password Validation)
 */

export {};

interface SignaturePadInstance {
  isEmpty: () => boolean;
  toData: () => unknown[];
  fromData: (data: unknown[]) => void;
  fromDataURL: (url: string, options?: { ratio?: number }) => void;
  clear: () => void;
  toDataURL: (type?: string) => string;
}

type SignaturePadConstructor = new (
  canvas: HTMLCanvasElement,
  options?: { backgroundColor?: string; penColor?: string }
) => SignaturePadInstance;

function initProfileSignature(): void {
  const canvas = document.getElementById('signature-pad') as HTMLCanvasElement | null;
  const form = document.getElementById('signatureForm') as HTMLFormElement | null;
  const clearBtn = document.getElementById('clear-signature');
  const dataInput = document.getElementById('signatureDataInput') as HTMLInputElement | null;
  const errorBox = document.getElementById('signatureErrorAlert');
  const SignaturePadCtor = (window as unknown as { SignaturePad?: SignaturePadConstructor }).SignaturePad;
  if (!canvas || !form || !SignaturePadCtor) return;

  const signaturePad = new SignaturePadCtor(canvas, {
    backgroundColor: 'rgba(255, 255, 255, 0)',
    penColor: 'rgb(15, 23, 42)',
  });

  let lastCanvasWidth = 0;
  function resizeCanvas(): void {
    const currentWidth = canvas!.offsetWidth;
    if (!currentWidth || currentWidth === lastCanvasWidth) return;
    lastCanvasWidth = currentWidth;
    const ratio = Math.max(window.devicePixelRatio || 1, 1);
    const data = signaturePad.isEmpty() ? null : signaturePad.toData();
    canvas!.width = currentWidth * ratio;
    canvas!.height = canvas!.offsetHeight * ratio;
    const ctx = canvas!.getContext('2d');
    if (ctx) ctx.scale(ratio, ratio);
    signaturePad.clear();
    if (data) signaturePad.fromData(data);
  }

  window.addEventListener('resize', resizeCanvas);
  resizeCanvas();

  const existingSvg = canvas.dataset.existingSvg || '';
  if (existingSvg.trim()) {
    const svgData = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(existingSvg)));
    signaturePad.fromDataURL(svgData, { ratio: 1 });
  }

  clearBtn?.addEventListener('click', () => {
    signaturePad.clear();
    const badge = document.getElementById('existing-signature-badge');
    if (badge) badge.style.display = 'none';
    if (errorBox) errorBox.classList.add('d-none');
  });

  form.addEventListener('submit', (e) => {
    if (signaturePad.isEmpty() && !existingSvg.trim()) {
      e.preventDefault();
      if (errorBox) {
        errorBox.classList.remove('d-none');
      }
      window.melodi?.announce?.(errorBox?.textContent || 'Signature requise', 'assertive');
      return;
    }
    if (!signaturePad.isEmpty() && dataInput) {
      const svgDataUrl = signaturePad.toDataURL('image/svg+xml');
      const svgStr = atob(svgDataUrl.split(',')[1] || '');
      dataInput.value = svgStr;
    }
  });
}

function initPasswordMatchValidation(): void {
  const form = document.getElementById('passwordChangeForm') as HTMLFormElement | null;
  const newPwd = document.getElementById('newPasswordInput') as HTMLInputElement | null;
  const confirmPwd = document.getElementById('confirmPasswordInput') as HTMLInputElement | null;
  const mismatchMsg = document.getElementById('passwordMismatch');
  if (!form || !newPwd || !confirmPwd || !mismatchMsg) return;

  function checkPasswords(): boolean {
    const mismatch = Boolean(confirmPwd!.value && newPwd!.value !== confirmPwd!.value);
    mismatchMsg!.style.display = mismatch ? 'block' : 'none';
    confirmPwd!.classList.toggle('ds-input-error', mismatch);
    confirmPwd!.setAttribute('aria-invalid', mismatch ? 'true' : 'false');
    return !mismatch;
  }

  newPwd.addEventListener('input', checkPasswords);
  confirmPwd.addEventListener('input', checkPasswords);

  form.addEventListener('submit', (e) => {
    if (!checkPasswords()) {
      e.preventDefault();
      confirmPwd.focus();
    }
  });
}

document.addEventListener('DOMContentLoaded', () => {
  initProfileSignature();
  initPasswordMatchValidation();
});

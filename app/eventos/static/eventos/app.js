// Comportamentos simples do site público (sem frameworks)

// Máscara de CPF: 12345678900 -> 123.456.789-00
document.querySelectorAll('[data-mascara="cpf"]').forEach((campo) => {
  campo.addEventListener('input', () => {
    const d = campo.value.replace(/\D/g, '').slice(0, 11);
    campo.value = d
      .replace(/(\d{3})(\d)/, '$1.$2')
      .replace(/(\d{3})(\d)/, '$1.$2')
      .replace(/(\d{3})(\d{1,2})$/, '$1-$2');
  });
});

// Total ao vivo na escolha de ingressos
const brl = (v) => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
document.querySelectorAll('[data-calcula-total]').forEach((form) => {
  const saida = form.querySelector('[data-total]');
  const atualizar = () => {
    let total = 0;
    form.querySelectorAll('select[data-preco]').forEach((s) => {
      total += Number(s.dataset.preco) * Number(s.value);
    });
    saida.value = brl(total);
    saida.textContent = brl(total);
  };
  form.addEventListener('change', atualizar);
  atualizar();
});

// Bandeira só aparece para cartão; débito aceita menos bandeiras
const blocoBandeira = document.querySelector('[data-bandeira]');
if (blocoBandeira) {
  const select = blocoBandeira.querySelector('select');
  const debito = blocoBandeira.dataset.debito.split(',');
  const sincronizar = () => {
    const forma = document.querySelector('input[name="forma"]:checked')?.value;
    blocoBandeira.hidden = !(forma === 'credito' || forma === 'debito');
    [...select.options].forEach((o) => {
      o.hidden = forma === 'debito' && o.value !== '' && !debito.includes(o.value);
    });
    if (select.selectedOptions[0]?.hidden) select.value = '';
  };
  document.querySelectorAll('input[name="forma"]').forEach((r) => r.addEventListener('change', sincronizar));
  sincronizar();
}

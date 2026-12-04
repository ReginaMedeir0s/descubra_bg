for (const form of document.querySelectorAll('.excluir')) {
    form.addEventListener('submit', (event) => {
        const nome = form.dataset.nome || 'este passeio';
        if (!window.confirm(`Excluir o passeio "${nome}"?`)) event.preventDefault();
    });
}
for (const form of document.querySelectorAll('form.cadastro')) {
    form.addEventListener('submit', (event) => {
        if (!form.reportValidity()) event.preventDefault();
    });
}

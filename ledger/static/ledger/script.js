document.addEventListener('DOMContentLoaded', function () {
    const form = document.querySelector('form');
    const descriptionInput = document.querySelector('input[name="description"]');
    const amountInput = document.querySelector('input[name="amount"]');

    form.addEventListener('submit', function (event) {
        const message = `Add expense "${descriptionInput.value}" for Rs.${amountInput.value}?`;
        const userConfirmed = confirm(message);

        if (!userConfirmed) {
            event.preventDefault();
        }
    });
});
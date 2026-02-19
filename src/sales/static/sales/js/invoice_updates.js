/* Sync Customer Name and Hide Raw ID */
document.addEventListener('DOMContentLoaded', function () {
    const customerInput = document.getElementById('id_customer');
    const nameInput = document.getElementById('id_customer_name');

    if (!customerInput) return;

    // 1. Setup Proxy Input (To show Name instead of ID)
    const proxyInput = document.createElement('input');
    proxyInput.type = 'text';
    proxyInput.id = 'id_customer_proxy';
    proxyInput.className = 'vTextField'; // Django admin style
    proxyInput.readOnly = true; // Use popup to select
    proxyInput.style.cursor = 'pointer';
    proxyInput.placeholder = 'Select Customer...';

    // Insert Proxy before the raw input
    customerInput.parentNode.insertBefore(proxyInput, customerInput);

    // Hide the real ID input (but keep it functional for Django)
    customerInput.style.display = 'none'; // Or type='hidden' if avoiding layout shifts
    // customerInput.type = 'hidden'; // Safer for layout, but ensure django js finds it

    // 2. Function to Sync Name from Django's display label
    function syncName() {
        // Django renders: <input id="id_customer"> ... <strong><a href="...">Name</a></strong>
        // We want to extract "Name" and put it in our Proxy and the customer_name field.
        setTimeout(() => {
            const wrapper = customerInput.parentNode;
            const link = wrapper.querySelector('strong a') || wrapper.querySelector('strong'); // Try 'strong a' first (link to change), then just 'strong'

            let nameText = '';
            if (link) {
                // Remove [Edit] or similar if present? Usually just Name.
                nameText = link.innerText || link.textContent;
            }

            if (nameText) {
                proxyInput.value = nameText.trim();
                // Also sync to the secondary field if it exists
                if (nameInput) nameInput.value = nameText.trim();

                // Optional: Hide the original strong tag since we are showing the name in the input?
                // wrapper.querySelector('strong').style.display = 'none'; 
                // Creating a cleaner look:
                if (wrapper.querySelector('strong')) wrapper.querySelector('strong').style.display = 'none';
            } else {
                // No name found (cleared?)
                // If ID is empty, clear proxy
                if (!customerInput.value) {
                    proxyInput.value = '';
                    if (nameInput) nameInput.value = '';
                }
            }
        }, 300); // Slight delay for Django's popup callback to render the label
    }

    // 3. Event Listeners
    // Listen for changes on the hidden ID input (triggered by popup)
    customerInput.addEventListener('change', syncName);

    // Allow clicking the proxy to open the popup (find sibling magnifier)
    proxyInput.addEventListener('click', function () {
        const magnifier = customerInput.parentNode.querySelector('.related-lookup');
        if (magnifier) magnifier.click();
    });

    // Initial Sync on Load
    syncName();
});

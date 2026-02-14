/* Toggle Billing Address Visibility */
document.addEventListener("DOMContentLoaded", function () {
    const toggleField = document.querySelector("#id_billing_same_as_shipping");

    // Select the Billing Address fieldset (Second Fieldset)
    // Django Admin Fieldsets: .module is the class for fieldsets
    // We assume Billing Address is the SECOND fieldset (index 1) if we grouped them.
    // OR we can select by checking if it contains billing fields.

    function getBillingFieldset() {
        const modules = document.querySelectorAll("fieldset.module");
        for (let module of modules) {
            if (module.innerHTML.includes("billing_address_line1")) {
                return module;
            }
        }
        return null; // Fallback
    }

    function toggleBilling() {
        const billingSet = getBillingFieldset();
        if (!billingSet) return;

        if (toggleField.checked) {
            billingSet.style.display = "none";
        } else {
            billingSet.style.display = "block";
        }
    }

    if (toggleField) {
        toggleField.addEventListener("change", toggleBilling);
        toggleBilling(); // Initial State
    }
});


document.addEventListener('DOMContentLoaded', function () {
    const $ = django.jQuery;
    const vendorField = $('#id_vendor');
    const poField = $('#id_purchase_order');

    if (!vendorField.length || !poField.length) {
        return;
    }

    // Function to update PO options
    function updatePOOptions(vendorId) {
        if (!vendorId) {
            poField.find('option').remove();
            poField.append(new Option('---------', ''));
            return;
        }

        // Keep current selection if any
        const currentVal = poField.val();

        fetch(`/purchase/api/vendor_pos/${vendorId}/`)
            .then(response => response.json())
            .then(data => {
                // Clear existing
                poField.find('option').remove();
                poField.append(new Option('---------', ''));

                // Add new options
                data.pos.forEach(po => {
                    const label = `${po.name} (Amount: ${po.amount_total})`;
                    const option = new Option(label, po.id);
                    poField.append(option);
                });

                // Restore selection if still valid (e.g. if editing)
                // Note: The API returns unbilled POs. If we are editing an existing Bill, 
                // the current PO might not be in the returned list because it IS now linked.
                // ideally the API should be smart enough, but for now let's see.
                if (currentVal) {
                    poField.val(currentVal);
                }
            })
            .catch(err => console.error("Error fetching POs:", err));
    }

    // Listen for changes
    vendorField.on('change', function () {
        updatePOOptions($(this).val());
    });

    // Initial load (if vendor is pre-selected)
    // Only trigger if we are Adding (not changing existing, unless we want to filter there too)
    // For now, trigger always to be safe.
    if (vendorField.val()) {
        // If we are editing, we might want to preserve the current PO even if it's not "unbilled" anymore.
        // But the API filters 'bills__isnull=True'. This logic is risky for Edit.
        // However, the request implies "once vendor is selected", which usually means creation flow.
        // Let's protect Edit mode: If PO field has a value on load, don't overwrite it immediately?
        // Or rely on the user re-selecting vendor to trigger update.

        if (!poField.val()) {
            updatePOOptions(vendorField.val());
        }
    }
});

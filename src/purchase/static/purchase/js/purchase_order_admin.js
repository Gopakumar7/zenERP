/* Purchase Order Admin Enhancements (v2 - Strict UoM/Price Logic) */
document.addEventListener('DOMContentLoaded', function () {
    const $ = django.jQuery;

    // Helper: Format Currency
    const currencySymbol = '$';

    function updateGrandTotal() {
        let total = 0;
        // Iterate all visible rows
        $('tr.form-row').each(function () {
            const row = $(this);
            if (row.is(':visible') && !row.hasClass('empty-form')) {
                const qtyVal = row.find('input[name*="quantity"]').val();
                let priceVal = row.find('input[name*="price_unit"]').val();

                const qty = parseFloat(qtyVal) || 0;
                const price = parseFloat(priceVal) || 0;

                total += (qty * price);
            }
        });

        // Update Grand Total Input
        const totalInput = $('#id_amount_total');
        if (totalInput.length) {
            totalInput.val(total.toFixed(2));
        } else {
            // Readonly case
            const readonlyTotal = $('.field-amount_total .readonly');
            if (readonlyTotal.length) readonlyTotal.text(total.toFixed(2));
        }
    }

    function injectInlineEnhancements(row) {
        const productSelect = row.find('select[name*="product"]');
        const uomSelect = row.find('select[name*="uom"]');

        if (!productSelect.length) return;

        const qtyInput = row.find('input[name*="quantity"]');
        const priceInput = row.find('input[name*="price_unit"]');

        function updateRowTotal() {
            const qty = parseFloat(qtyInput.val()) || 0;
            const price = parseFloat(priceInput.val()) || 0;
            const sub = qty * price;

            const subInput = row.find('input[name*="subtotal"]');
            if (subInput.length) {
                subInput.val(sub.toFixed(2));
            } else {
                const subP = row.find('.field-subtotal p');
                if (subP.length) subP.text(sub.toFixed(2));
            }
            updateGrandTotal();
        }

        // Logic to fetch price strictly
        function fetchPrice() {
            const productId = productSelect.val();
            const uomId = uomSelect.val();

            // STRICT: Both must be present
            if (!productId || !uomId) {
                console.log("Waiting for both Product and UoM to be selected...");
                return;
            }

            console.log(`Fetching cost for Product ${productId} + UoM ${uomId}`);

            // Fetch Cost with UoM param
            fetch(`/purchase/api/product_cost/${productId}/?uom_id=${uomId}`)
                .then(r => r.json())
                .then(data => {
                    if (priceInput.length) {
                        priceInput.val(data.cost); // Use the converted cost
                        updateRowTotal();
                    }
                });
        }

        // Event: Product Change
        // 1. Fetch info (Valid UoMs)
        // 2. Populate Dropdown
        // 3. Auto-select default UoM
        // 4. Trigger Price Fetch (if UoM selected)
        productSelect.on('change', function () {
            const productId = this.value;
            if (!productId) {
                // Clear UoM?
                uomSelect.empty();
                return;
            }

            // Initial API call just to get UoMs (no price set yet)
            // Reuse the same endpoint, simple call
            fetch(`/purchase/api/product_cost/${productId}/`)
                .then(r => r.json())
                .then(data => {
                    // Update UoM Dropdown
                    if (uomSelect.length) {
                        const currentUom = uomSelect.val(); // Preserve if matches? 
                        uomSelect.empty();

                        // Add empty option
                        uomSelect.append(new Option('---------', ''));

                        if (data.valid_uoms && data.valid_uoms.length > 0) {
                            data.valid_uoms.forEach(u => {
                                uomSelect.append(new Option(u.name, u.id));
                            });
                        }

                        // Auto-select Default Logic
                        if (data.uom_id) {
                            uomSelect.val(data.uom_id);
                        }
                    }

                    // Attempt Price Fetch
                    fetchPrice();
                });
        });

        // Event: UoM Change
        uomSelect.on('change', function () {
            fetchPrice();
        });

        // Calc Events
        qtyInput.on('input change', updateRowTotal);
        priceInput.on('input change', updateRowTotal);
    }

    // Apply to existing rows
    $('tr.form-row').each(function () {
        injectInlineEnhancements($(this));
    });

    // Observer for new rows
    const observer = new MutationObserver(function (mutations) {
        mutations.forEach(function (mutation) {
            if (mutation.addedNodes.length) {
                $(mutation.addedNodes).each(function () {
                    const node = $(this);
                    if (node.is('tr') && node.hasClass('form-row')) {
                        injectInlineEnhancements(node);
                    }
                });
            }
        });
    });

    $('.inline-group').each(function () {
        observer.observe(this, { childList: true, subtree: true });
    });
});

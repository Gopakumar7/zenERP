/* Sales Order Admin Enhancements */

document.addEventListener('DOMContentLoaded', function () {
    const $ = django.jQuery;

    // --- 1. Customer Auto-Fill Logic ---
    const customerSelect = $('#id_customer');

    // Visual Debugging: Append a small dot to the label to confirm JS is running
    $('label[for="id_customer"]').append('<span style="color:green; font-weight:bold; font-size:10px; margin-left:5px;">(JS Active)</span>');

    function fetchCustomerDetails(customerId) {
        if (!customerId) return;

        // Show loading state
        $('#id_customer_phone, #id_customer_address').css('opacity', '0.5');

        fetch(`/sales/api/customer_details/${customerId}/`)
            .then(response => {
                if (!response.ok) throw new Error('Network response was not ok');
                return response.json();
            })
            .then(data => {
                // Restore opacity
                $('#id_customer_phone, #id_customer_address').css('opacity', '1');

                // Handle Input Fields (Add Mode)
                $('#id_customer_phone').val(data.phone);
                $('#id_customer_address').val(data.address);

                // Handle Readonly Fields (Edit Mode or Readonly rendering)
                // Django Admin Readonly field wrapper: .field-field_name .readonly
                $('.field-customer_phone .readonly').text(data.phone);
                $('.field-customer_address .readonly').text(data.address);
            })
            .catch(error => {
                console.error('Error fetching customer details:', error);
                // alert('Error fetching details'); // Uncomment if desperate
            });
    }

    // Bind to multiple events for robustness (Standard Change + Select2)
    $(document).on('change select2:select', '#id_customer', function () {
        console.log('Customer change detected');
        // Handle both select standard (this.value) and Select2 event data
        let val = $(this).val();
        fetchCustomerDetails(val);
    });

    // Initial check (if page reloaded with value)
    if (customerSelect.val()) {
        fetchCustomerDetails(customerSelect.val());
    }

    // --- 2. Inline Enhancements (Stock & History) ---

    function injectInlineEnhancements(row) {
        // Row is a jQuery object of the TR
        // Look for any select that contains 'product' in its name
        const productSelect = row.find('select[name*="product"]');

        if (!productSelect.length) {
            return;
        }

        console.log("Found product select in row:", row.attr('id'));

        // Create Icons
        const iconsHtml = `
            <span class="inline-actions" style="margin-left: 5px; display: inline-block; vertical-align: middle; white-space: nowrap;">
                <span class="stock-icon" style="cursor: pointer; color: #ccc; font-size: 1.2em; margin-right:5px;" title="Check Stock">●</span>
                <span class="history-icon" style="cursor: pointer; color: #ccc; font-size: 1.2em;" title="Price History">🕒</span>
            </span>
        `;

        // Insert after product select
        const wrapper = productSelect.closest('.related-widget-wrapper');
        if (row.find('.inline-actions').length === 0) {
            if (wrapper.length) {
                wrapper.append(iconsHtml);
                wrapper.css('display', 'inline-flex');
                wrapper.css('align-items', 'center');
            } else {
                productSelect.after(iconsHtml);
            }
        }

        const stockIcon = row.find('.stock-icon');
        const historyIcon = row.find('.history-icon');

        // Fields for Calculation
        const qtyInput = row.find('input[name*="quantity"]');
        const priceInput = row.find('input[name*="price_unit"]');
        const subtotalField = row.find('.field-subtotal p');

        // Helper to update Subtotal
        function updateRowTotal() {
            const qty = parseFloat(qtyInput.val()) || 0;
            const price = parseFloat(priceInput.val()) || 0;
            const sub = qty * price;

            const subInput = row.find('input[name*="subtotal"]');
            if (subInput.length) {
                subInput.val(sub.toFixed(2));
            } else {
                if (subtotalField.length) subtotalField.text(sub.toFixed(2));
                else row.find('.field-subtotal').text(sub.toFixed(2));
            }

            updateGrandTotal();
        }

        // Helper to Update Icons (Stock & History)
        function updateIcons(productId) {
            if (!productId) {
                stockIcon.css('color', '#ccc');
                historyIcon.css('color', '#ccc').off('click');
                return;
            }

            // Stock Check
            fetch(`/sales/api/stock_check/${productId}/`)
                .then(r => r.json())
                .then(data => {
                    let color = '#d32f2f'; // Red
                    if (data.net >= 10) color = '#388e3c'; // Green
                    else if (data.net > 0) color = '#81c784'; // Light Green

                    stockIcon.css('color', color);
                    stockIcon.data('stock-data', data);
                });

            // History Check
            let custId = $('#id_customer').val();

            // If read-only (Edit Mode), try to extract from link
            if (!custId) {
                const link = $('.field-customer .readonly a').attr('href');
                if (link) {
                    const match = link.match(/customer\/(\d+)\//);
                    if (match) custId = match[1];
                } else {
                    // Fallback: Check if it's just text (if user doesn't have change perm)
                    // This is harder, skipping for now unless needed. 
                    // Assuming standard admin rendering.
                }
            }

            if (custId) {
                historyIcon.css('color', '#1976d2');
                historyIcon.off('click').on('click', function () {
                    fetch(`/sales/api/price_history/${custId}/${productId}/`)
                        .then(r => r.json())
                        .then(data => showHistoryModal(data, productId));
                });
            } else {
                historyIcon.css('color', '#ccc').off('click');
            }
        }

        // Event: Product Change
        productSelect.on('change', function () {
            const productId = this.value;
            console.log("Product changed inline:", productId);

            // Update Price (Only on manual change)
            if (productId) {
                fetch(`/sales/product_details/${productId}/`)
                    .then(r => r.json())
                    .then(data => {
                        if (priceInput.length) {
                            priceInput.val(data.price);
                            updateRowTotal();
                        }
                    });
            }

            // Update Icons
            updateIcons(productId);
        });

        // Initialize Icons for existing data (Page Load)
        if (productSelect.val()) {
            updateIcons(productSelect.val());
        }

        // Calc Events
        qtyInput.on('input change', updateRowTotal);
        priceInput.on('input change', updateRowTotal);

        // Click Events
        stockIcon.on('click', function () {
            const data = $(this).data('stock-data');
            if (data) showStockModal(data);
        });
    }

    function updateGrandTotal() {
        let total = 0;
        // Iterate all visible rows
        $('tr.form-row').each(function () {
            const row = $(this);
            // Verify it's not a deleted row (if using django-dynamic-formset which hides rows)
            if (row.is(':visible') && !row.hasClass('empty-form')) {
                const qty = parseFloat(row.find('input[name*="quantity"]').val()) || 0;
                const price = parseFloat(row.find('input[name*="price_unit"]').val()) || 0;
                total += (qty * price);
            }
        });

        // Update Grand Total Field
        // Assuming field is 'amount_total' and it might be readonly
        const totalInput = $('#id_amount_total');
        if (totalInput.length) {
            totalInput.val(total.toFixed(2));
        } else {
            // If readonly text
            $('.field-amount_total .readonly').text(total.toFixed(2));
        }
    }

    // Modal Helpers (Simple Admin style)
    function showStockModal(data) {
        const content = `
            <div>
                <p><strong>Available:</strong> ${data.available}</p>
                <p><strong>Reserved:</strong> ${data.reserved}</p>
                <p style="border-top: 1px solid #ccc; margin-top: 5px; padding-top: 5px;">
                    <strong>Net:</strong> ${data.net}
                </p>
                <ul style="font-size: 0.9em; color: #666; padding-left: 15px;">
                    ${data.locations.map(l => `<li>${l.location__name}: ${l.quantity}</li>`).join('')}
                </ul>
            </div>
        `;
        showAdminModal("Stock Check", content);
    }

    function showHistoryModal(data, pid) {
        let content = '';
        if (data.history.length === 0) {
            content = '<p>No recent history.</p>';
        } else {
            content = '<ul style="padding-left: 15px;">' +
                data.history.map(h => `<li>${h.date}: ${h.qty} @ ${h.price}</li>`).join('') +
                '</ul>';
        }
        showAdminModal("Price History", content);
    }

    function showAdminModal(title, content) {
        // Remove existing
        $('#admin-custom-modal').remove();

        const modal = `
            <div id="admin-custom-modal" style="position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.5); z-index: 1000; display: flex; align-items: center; justify-content: center;">
                <div style="background: white; padding: 20px; border-radius: 4px; width: 300px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                    <h3 style="margin-top: 0; margin-bottom: 10px; font-size: 1.2em;">${title}</h3>
                    ${content}
                    <button onclick="document.getElementById('admin-custom-modal').remove()" style="margin-top: 15px; width: 100%; padding: 5px; cursor: pointer;">Close</button>
                </div>
            </div>
        `;
        $('body').append(modal);
    }

    // Apply to existing rows using Generic Selector
    // Find all rows in inline groups that contain a field-product
    $('tr.form-row').each(function () {
        injectInlineEnhancements($(this));
    });

    // Observer for new rows
    const observer = new MutationObserver(function (mutations) {
        mutations.forEach(function (mutation) {
            if (mutation.addedNodes.length) {
                $(mutation.addedNodes).each(function () {
                    const node = $(this);
                    // Check if it's a table row
                    if (node.is('tr') && node.hasClass('form-row')) {
                        injectInlineEnhancements(node);
                    }
                });
            }
        });
    });

    // Observe all inline groups to be safe
    $('.inline-group').each(function () {
        observer.observe(this, { childList: true, subtree: true });
    });
});

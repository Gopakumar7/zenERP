/* Shared JS to Preview PO Lines in GRN and Vendor Bill Admin */
document.addEventListener('DOMContentLoaded', function () {
    const $ = django.jQuery;
    console.log("PO Preview Script Loaded");

    const poField = $('#id_purchase_order');
    // If select2 is used, the ID might be hidden or different.

    // Check if field exists
    if (!poField.length) {
        // ... (Readonly logic preserved)
        const readonlyField = $('.field-purchase_order .readonly');
        if (readonlyField.length) {
            const link = readonlyField.find('a');
            if (link.length) {
                const href = link.attr('href');
                const match = href.match(/\/(\d+)\/change\//);
                if (match && match[1]) {
                    renderTable(match[1], readonlyField.closest('.form-row'));
                }
            }
        }
        return;
    }

    function renderTable(poId, appendTarget) {
        // Remove existing
        $('#po-lines-container').remove();

        if (!poId) return;

        const container = $('<div id="po-lines-container" style="margin-top: 10px; padding: 15px; background: #f8f9fa; border: 1px solid #e9ecef; border-radius: 4px; max-width: 100%;"></div>');
        container.html('<p style="color:#666;">Loading Order Details...</p>');

        if (appendTarget) {
            appendTarget.append(container);
        } else {
            poField.closest('.form-row').append(container);
        }

        fetch(`/purchase/api/po_lines/${poId}/`)
            .then(async response => {
                if (!response.ok) {
                    const text = await response.text();
                    throw new Error(`Server Error: ${response.status} - ${text.substring(0, 100)}`);
                }
                return response.json();
            })
            .then(data => {
                if (data.lines && data.lines.length > 0) {
                    let html = '<h4 style="margin: 0 0 10px 0; color: #495057; font-size: 13px; text-transform: uppercase;">Order Items Preview</h4>';
                    html += '<table style="width:100%; border-collapse: collapse; font-size: 13px;">';
                    html += '<thead style="background: #e9ecef;"><tr><th style="padding: 8px; border: 1px solid #dee2e6;">Product</th><th style="padding: 8px; border: 1px solid #dee2e6;">Qty</th><th style="padding: 8px; border: 1px solid #dee2e6;">UoM</th></tr></thead>';
                    html += '<tbody>';

                    data.lines.forEach(line => {
                        html += `<tr>
                            <td style="padding: 8px; border: 1px solid #dee2e6;">${line.product}</td>
                            <td style="padding: 8px; border: 1px solid #dee2e6;">${line.qty}</td>
                            <td style="padding: 8px; border: 1px solid #dee2e6;">${line.uom}</td>
                        </tr>`;
                    });

                    html += '</tbody></table>';
                    container.html(html);
                } else {
                    container.html('<p style="margin:0; color: #888;">No items found in this order.</p>');
                }
            })
            .catch(err => {
                console.error("Error fetching PO lines:", err);
                container.html(`<p style="color:red; margin:0;">Error loading items: ${err.message}</p>`);
            });
    }

    poField.on('change', function () {
        renderTable($(this).val());
    });

    if (poField.val()) {
        renderTable(poField.val());
    }
});

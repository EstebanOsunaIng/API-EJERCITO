// Función para confirmar y eliminar registro militar
function confirmDelete(recordId) {
    if (confirm('¿Estás seguro de que deseas eliminar este expediente militar? Esta acción no se puede deshacer.')) {
        deleteRecord(recordId);
    }
}

// Función para eliminar registro
function deleteRecord(recordId) {
    // Mostrar indicador de carga
    const deleteBtn = document.querySelector(`button[onclick="confirmDelete(${recordId})"]`);
    if (deleteBtn) {
        deleteBtn.disabled = true;
        deleteBtn.textContent = 'Eliminando...';
    }

    fetch(`/delete_military_data/${recordId}`, {
        method: 'DELETE',
        headers: {
            'Content-Type': 'application/json',
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Mostrar mensaje de éxito
            alert(data.message);
            // Redirigir al dashboard o recargar la página
            window.location.href = '/dashboard';
        } else {
            // Mostrar mensaje de error
            alert('Error: ' + data.message);
            // Restaurar botón
            if (deleteBtn) {
                deleteBtn.disabled = false;
                deleteBtn.textContent = 'Eliminar';
            }
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error de conexión. Por favor intenta de nuevo.');
        // Restaurar botón
        if (deleteBtn) {
            deleteBtn.disabled = false;
            deleteBtn.textContent = 'Eliminar';
        }
    });
}

// Función para cargar datos en el formulario de actualización
function loadDataForEdit(recordId) {
    fetch(`/api/military_data/${recordId}`)
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            const militaryData = data.data;
            
            // Llenar el formulario con los datos existentes
            document.getElementById('full_name').value = militaryData.full_name || '';
            document.getElementById('military_id').value = militaryData.military_id || '';
            document.getElementById('rank').value = militaryData.rank || '';
            document.getElementById('unit').value = militaryData.unit || '';
            document.getElementById('visit_area').value = militaryData.visit_area || '';
            document.getElementById('entry_datetime').value = militaryData.entry_datetime || '';
            document.getElementById('purpose').value = militaryData.purpose || '';
            document.getElementById('digital_signature').value = militaryData.digital_signature || '';
            
            // Mostrar imagen existente si hay una
            if (militaryData.photo_data) {
                const imgPreview = document.getElementById('photo_preview');
                if (imgPreview) {
                    imgPreview.src = 'data:image/jpeg;base64,' + militaryData.photo_data;
                    imgPreview.style.display = 'block';
                }
            }
            
            // Cambiar el formulario para modo actualización
            const form = document.getElementById('military_form');
            if (form) {
                form.action = `/update_military_data/${recordId}`;
                
                // Cambiar el texto del botón de submit
                const submitBtn = form.querySelector('button[type="submit"]');
                if (submitBtn) {
                    submitBtn.textContent = 'Actualizar Datos';
                }
                
                // Agregar campo hidden para identificar que es actualización
                let updateIdInput = document.getElementById('update_id');
                if (!updateIdInput) {
                    updateIdInput = document.createElement('input');
                    updateIdInput.type = 'hidden';
                    updateIdInput.id = 'update_id';
                    updateIdInput.name = 'update_id';
                    form.appendChild(updateIdInput);
                }
                updateIdInput.value = recordId;
            }
            
            // Mostrar el modal o formulario
            const modal = document.getElementById('militaryModal');
            if (modal) {
                modal.style.display = 'block';
            }
            
        } else {
            alert('Error al cargar los datos: ' + data.message);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error de conexión al cargar los datos.');
    });
}

// Función para abrir el modal en modo creación
function openCreateModal() {
    // Limpiar el formulario
    const form = document.getElementById('military_form');
    if (form) {
        form.reset();
        form.action = '/capture_military_data';
        
        // Restaurar el texto del botón
        const submitBtn = form.querySelector('button[type="submit"]');
        if (submitBtn) {
            submitBtn.textContent = 'Guardar Datos';
        }
        
        // Remover campo de update_id si existe
        const updateIdInput = document.getElementById('update_id');
        if (updateIdInput) {
            updateIdInput.remove();
        }
        
        // Ocultar preview de imagen
        const imgPreview = document.getElementById('photo_preview');
        if (imgPreview) {
            imgPreview.style.display = 'none';
        }
    }
    
    // Mostrar el modal
    const modal = document.getElementById('militaryModal');
    if (modal) {
        modal.style.display = 'block';
    }
}

// Función para cerrar el modal
function closeModal() {
    const modal = document.getElementById('militaryModal');
    if (modal) {
        modal.style.display = 'none';
    }
}

// Preview de imagen cuando se selecciona un archivo
function previewImage(input) {
    if (input.files && input.files[0]) {
        const reader = new FileReader();
        reader.onload = function(e) {
            const preview = document.getElementById('photo_preview');
            if (preview) {
                preview.src = e.target.result;
                preview.style.display = 'block';
            }
        };
        reader.readAsDataURL(input.files[0]);
    }
}

// Validación del formulario
function validateMilitaryForm() {
    const requiredFields = ['full_name', 'military_id', 'rank', 'unit'];
    let isValid = true;
    
    requiredFields.forEach(fieldId => {
        const field = document.getElementById(fieldId);
        if (field && !field.value.trim()) {
            field.style.borderColor = '#dc3545';
            isValid = false;
        } else if (field) {
            field.style.borderColor = '';
        }
    });
    
    if (!isValid) {
        alert('Por favor completa todos los campos requeridos.');
        return false;
    }
    
    return true;
}

// Inicialización cuando se carga la página
document.addEventListener('DOMContentLoaded', function() {
    // Agregar event listener al formulario si existe
    const form = document.getElementById('military_form');
    if (form) {
        form.addEventListener('submit', function(e) {
            if (!validateMilitaryForm()) {
                e.preventDefault();
                return false;
            }
            
            // Mostrar indicador de carga
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.textContent = 'Guardando...';
            }
        });
    }
    
    // Event listener para input de foto
    const photoInput = document.getElementById('photo');
    if (photoInput) {
        photoInput.addEventListener('change', function() {
            previewImage(this);
        });
    }
    
    // Cerrar modal al hacer click fuera de él
    const modal = document.getElementById('militaryModal');
    if (modal) {
        modal.addEventListener('click', function(e) {
            if (e.target === modal) {
                closeModal();
            }
        });
    }
});

// Función para generar firma digital automática
function generateSignature() {
    const timestamp = Date.now();
    const random = Math.random().toString(36).substring(2, 8).toUpperCase();
    const signature = `MIL-${timestamp.toString().slice(-6)}-${random}`;
    
    const signatureField = document.getElementById('digital_signature');
    if (signatureField) {
        signatureField.value = signature;
    }
    
    return signature;
}

// Función para auto-generar firma si está vacía al enviar
function ensureSignature() {
    const signatureField = document.getElementById('digital_signature');
    if (signatureField && !signatureField.value.trim()) {
        generateSignature();
    }
}